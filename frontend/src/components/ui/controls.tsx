"use client";
import { useEffect, useRef, type ReactNode, type ComponentProps } from "react";
import { X, CheckCircle2 } from "lucide-react";
import { cn } from "@/lib/utils";

export function Button({ className, ...props }: ComponentProps<"button">) {
  return (
    <button type="button" className={cn("control", className)} {...props} />
  );
}
export function Field({
  label,
  ...props
}: ComponentProps<"input"> & { label: string }) {
  return <input aria-label={label} className="control min-w-0" {...props} />;
}
export function Select({
  label,
  ...props
}: ComponentProps<"select"> & { label: string }) {
  return (
    <select aria-label={label} className="control max-w-full" {...props} />
  );
}
export function Segments<T extends string>({
  options,
  value,
  change,
  label,
}: {
  options: readonly T[];
  value: T;
  change: (next: T) => void;
  label: string;
}) {
  return (
    <div role="group" aria-label={label} className="segments">
      {options.map((item) => (
        <button
          key={item}
          type="button"
          aria-pressed={item === value}
          onClick={() => change(item)}
        >
          {item}
        </button>
      ))}
    </div>
  );
}
export function Dialog({
  title,
  children,
  close,
  className,
}: {
  title: string;
  children: ReactNode;
  close: () => void;
  className?: string;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current!;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog
      aria-label={title}
      ref={ref}
      onCancel={(e) => {
        e.preventDefault();
        close();
      }}
      className={cn("modal", className)}
      onClick={(e) => {
        if (e.target === e.currentTarget) close();
      }}
    >
      <div className="p-5">
        <header className="flex items-center justify-between gap-4 mb-5">
          <h2 className="font-semibold">{title}</h2>
          <Button aria-label="Close dialog" onClick={close}>
            <X size={16} />
          </Button>
        </header>
        {children}
      </div>
    </dialog>
  );
}
export function Notice({ children }: { children: ReactNode }) {
  return (
    <div className="flex gap-2 items-center text-sm text-accent" role="status">
      <CheckCircle2 size={16} />
      {children}
    </div>
  );
}
export function Hint({
  text,
  children,
}: {
  text: string;
  children: ReactNode;
}) {
  return (
    <span tabIndex={0} className="hint">
      {children}
      <span role="tooltip">{text}</span>
    </span>
  );
}
export function ScrollTable({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <div
      tabIndex={0}
      role="region"
      aria-label={label}
      className="overflow-x-auto"
    >
      <table className="w-full text-left text-xs">{children}</table>
    </div>
  );
}
export function Empty({ children }: { children: ReactNode }) {
  return (
    <p
      role="status"
      className="p-6 text-sm text-muted text-center border border-dashed border-ink/20 rounded-lg"
    >
      {children}
    </p>
  );
}
