import { useEffect, useId, useRef } from "react";

type ConfirmDialogProps = {
  open: boolean;
  title: string;
  body: string;
  confirmLabel?: string;
  cancelLabel?: string;
  destructive?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
};

export function ConfirmDialog({
  open,
  title,
  body,
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  destructive = false,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  const ref = useRef<HTMLDialogElement | null>(null);
  const titleId = useId();

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (open && !el.open) {
      el.showModal();
    } else if (!open && el.open) {
      el.close();
    }
  }, [open]);

  return (
    <dialog
      ref={ref}
      className="confirm-dialog"
      aria-labelledby={titleId}
      onClose={() => {
        const el = ref.current;
        const val = el?.returnValue ?? "";
        if (el) el.returnValue = "";
        if (val === "confirm") {
          onConfirm();
        } else {
          onCancel();
        }
      }}
    >
      <h1 id={titleId}>{title}</h1>
      <p className="muted">{body}</p>
      <form method="dialog" className="row-actions" style={{ justifyContent: "flex-end" }}>
        <button type="submit" value="cancel" className="btn" autoFocus={destructive}>
          {cancelLabel}
        </button>
        <button
          type="submit"
          value="confirm"
          className={destructive ? "btn btn--danger" : "btn btn--primary"}
          autoFocus={!destructive}
        >
          {confirmLabel}
        </button>
      </form>
    </dialog>
  );
}
