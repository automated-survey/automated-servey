"""Read a page's structure through the DOM. Read-only: nothing is clicked or typed here."""

from typing import Any, Protocol

from app.browser.snapshot import FieldInfo, PageSnapshot

# Runs inside the page. Returns plain JSON. Builds a stable selector for each control.
_INSPECT_JS = r"""
() => {
  const sel = (el) => {
    if (el.id) return '#' + CSS.escape(el.id);
    const name = el.getAttribute('name');
    const tag = el.tagName.toLowerCase();
    if (name) return `${tag}[name="${CSS.escape(name)}"]`;
    const all = Array.from(document.querySelectorAll(tag));
    return `${tag}:nth-of-type(${all.indexOf(el) + 1})`;
  };
  const groupLabel = (el) => {
    const fs = el.closest('fieldset');
    const lg = fs && fs.querySelector('legend');
    return lg ? lg.innerText.trim() : (el.getAttribute('aria-label') || el.name || null);
  };
  const labelFor = (el) => {
    if (el.labels && el.labels.length) return el.labels[0].innerText.trim();
    const fs = el.closest('fieldset');
    if (fs) { const lg = fs.querySelector('legend'); if (lg) return lg.innerText.trim(); }
    return el.getAttribute('aria-label') || el.getAttribute('placeholder') || null;
  };
  const fields = [];
  const seenRadio = new Set();
  for (const el of document.querySelectorAll('input, select, textarea')) {
    const tag = el.tagName.toLowerCase();
    const type = tag === 'select' ? 'select' : tag === 'textarea' ? 'textarea' : (el.type || 'text');
    if (type === 'radio') {
      if (seenRadio.has(el.name)) continue;
      seenRadio.add(el.name);
      const group = Array.from(document.querySelectorAll(`input[type=radio][name="${CSS.escape(el.name)}"]`));
      fields.push({
        selector: sel(el), tag, type, name: el.name || null,
        label: groupLabel(el),
        profile_key: el.closest('[data-profile-field]')?.getAttribute('data-profile-field') || null,
        options: group.map((r) => (r.labels && r.labels[0] ? r.labels[0].innerText.trim() : r.value)),
        required: group.some((r) => r.required),
        value: (group.find((r) => r.checked) || {}).value || null,
      });
      continue;
    }
    fields.push({
      selector: sel(el), tag, type, name: el.getAttribute('name'),
      label: labelFor(el),
      profile_key: el.getAttribute('data-profile-field')
        || el.closest('[data-profile-field]')?.getAttribute('data-profile-field') || null,
      options: tag === 'select' ? Array.from(el.options).map((o) => o.text.trim()) : [],
      required: !!el.required,
      value: type === 'password' ? null : (el.value || null),
    });
  }
  const meta = {};
  for (const m of document.querySelectorAll('meta[name], meta[property]')) {
    const k = (m.getAttribute('name') || m.getAttribute('property')).toLowerCase();
    if (['robots', 'description', 'og:title'].includes(k) || k.startsWith('survey:')) {
      meta[k] = m.getAttribute('content') || '';
    }
  }
  const dataAttrs = {};
  for (const host of [document.body, document.querySelector('[data-survey]')]) {
    if (!host) continue;
    for (const [k, v] of Object.entries(host.dataset)) {
      if (k.startsWith('survey')) dataAttrs[k] = v;
    }
  }
  return {
    title: document.title || '',
    headings: Array.from(document.querySelectorAll('h1, h2, h3, legend')).map((h) => h.innerText.trim()).slice(0, 30),
    text_excerpt: (document.body ? document.body.innerText : '').slice(0, 2000),
    fields,
    buttons: Array.from(document.querySelectorAll('button, input[type=submit], input[type=button]'))
      .map((b) => (b.innerText || b.value || '').trim()).filter(Boolean).slice(0, 30),
    iframe_srcs: Array.from(document.querySelectorAll('iframe')).map((f) => f.src).filter(Boolean),
    meta,
    data_attrs: dataAttrs,
  };
}
"""

_SKIP_TYPES = {"submit", "button", "reset", "image"}


class EvaluatesJs(Protocol):
    @property
    def url(self) -> str: ...

    def evaluate(self, expression: str) -> Any: ...


class PageInspector:
    def snapshot(self, page: EvaluatesJs, http_status: int | None) -> PageSnapshot:
        raw = page.evaluate(_INSPECT_JS)
        fields = [
            FieldInfo(
                selector=f["selector"],
                tag=f["tag"],
                type=f["type"],
                name=f.get("name"),
                label=f.get("label"),
                profile_key=f.get("profile_key"),
                options=list(f.get("options") or []),
                required=bool(f.get("required")),
                value=f.get("value"),
            )
            for f in raw["fields"]
            if f["type"] not in _SKIP_TYPES
        ]
        return PageSnapshot(
            url=page.url,
            http_status=http_status,
            title=raw["title"],
            headings=raw["headings"],
            text_excerpt=raw["text_excerpt"],
            fields=fields,
            buttons=raw["buttons"],
            iframe_srcs=raw["iframe_srcs"],
            meta=raw["meta"],
            data_attrs=raw["data_attrs"],
        )


def capture_metadata(s: PageSnapshot) -> dict[str, Any]:
    """Metadata the page publishes about itself. Only explicit signals; nothing inferred."""
    d = s.data_attrs
    m = s.meta

    def first(*vals: str | None) -> str | None:
        return next((v for v in vals if v), None)

    out: dict[str, Any] = {
        "title": first(d.get("surveyTitle"), m.get("survey:title"), m.get("og:title"), s.title),
        "external_id": first(d.get("surveyId"), m.get("survey:id")),
        "estimated_reward": first(d.get("surveyReward"), m.get("survey:reward")),
        "reward_currency": first(d.get("surveyCurrency"), m.get("survey:currency")),
        "estimated_duration_minutes": first(d.get("surveyDuration"), m.get("survey:duration")),
        "question_count": len(s.fields),
    }
    return {k: v for k, v in out.items() if v not in (None, "")}
