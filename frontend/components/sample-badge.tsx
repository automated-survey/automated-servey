import { Badge } from "@/components/ui/badge";

/** Marks content that comes from lib/mock and is not real data. */
export function SampleBadge() {
  return (
    <Badge variant="sample" title="Example data for layout. Not real.">
      Sample data
    </Badge>
  );
}
