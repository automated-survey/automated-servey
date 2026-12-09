import Link from "next/link";

export default function NotFound() {
  return (
    <div className="flex flex-col items-center gap-2 py-24 text-center">
      <p className="text-lg font-medium">Page not found</p>
      <Link href="/" className="text-primary text-sm hover:underline">
        Back to overview
      </Link>
    </div>
  );
}
