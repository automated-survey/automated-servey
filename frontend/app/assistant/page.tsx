import { PageHeader } from "@/components/page-header";
import { AssistantWorkspace } from "@/features/assistant/assistant-workspace";

export const metadata = { title: "AI Assistant" };

export default function AssistantPage() {
  return (
    <>
      <PageHeader
        title="AI Assistant"
        description="Translate and understand survey questions. You always choose and submit your own answers."
      />
      <AssistantWorkspace />
    </>
  );
}
