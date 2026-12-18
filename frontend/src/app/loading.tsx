export default function Loading() {
  return (
    <section aria-busy="true" role="status" className="space-y-4 p-4">
      <span className="sr-only">Loading workspace</span>
      <div className="h-10 w-2/5 animate-pulse rounded-lg bg-raised" />
      <div className="h-[55vh] animate-pulse rounded-xl bg-panel" />
    </section>
  );
}
