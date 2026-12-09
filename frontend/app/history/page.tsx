import { PageHeader } from "@/components/page-header";
import { HistoryPage } from "@/features/history/history-page";

export const metadata = { title: "History" };

export default function Page() {
  return (
    <>
      <PageHeader title="History" description="Everything that changed, newest first." />
      <HistoryPage />
    </>
  );
}
