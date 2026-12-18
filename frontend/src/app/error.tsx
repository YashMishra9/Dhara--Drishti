"use client";
import { Button } from "@/components/ui/controls";
export default function ErrorPage({ reset }: { reset: () => void }) {
  return (
    <section role="alert" className="surface p-8 space-y-4">
      <h1>This view could not load</h1>
      <p>Check your connection or open another section.</p>
      <Button onClick={reset}>Try again</Button>
    </section>
  );
}
