import { Construction } from "lucide-react";

import { PageHeader } from "@/components/page-header";
import { Card, CardContent } from "@/components/ui/card";
import { NAV_ITEMS } from "@/lib/nav";

export function PlaceholderPage({ href, phase }: { href: string; phase: string }) {
  const item = NAV_ITEMS.find((n) => n.href === href);
  const title = item?.label ?? "Coming soon";
  return (
    <>
      <PageHeader title={title} description={item?.description} />
      <Card>
        <CardContent className="flex flex-col items-center gap-3 py-16 text-center">
          <Construction className="text-muted-foreground size-8" aria-hidden />
          <p className="font-medium">Not built yet</p>
          <p className="text-muted-foreground max-w-sm text-sm">
            This section is planned for {phase} of the roadmap.
          </p>
        </CardContent>
      </Card>
    </>
  );
}
