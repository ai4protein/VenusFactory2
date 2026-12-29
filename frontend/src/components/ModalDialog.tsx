import { useLayoutEffect, useRef, type KeyboardEvent, type ReactNode } from 'react';

type Props = {
  className: string;
  children: ReactNode;
  onDismiss: () => void;
} & ({ labelledBy: string; label?: never } | { label: string; labelledBy?: never });

const controls = 'a[href],button,input,select,textarea,summary,[tabindex],[contenteditable="true"]';

function canTabTo(el: HTMLElement) {
  if (el.tabIndex < 0 || el.matches(':disabled') || el.closest('[inert]')) return false;
  // In Chromium, descendants of a collapsed <details> can still report a
  // layout rectangle. Only the first summary and its children remain active.
  for (let parent = el.parentElement; parent; parent = parent.parentElement) {
    if (parent instanceof HTMLDetailsElement && !parent.open &&
        !parent.querySelector(':scope > summary')?.contains(el)) return false;
  }
  return el.getClientRects().length > 0 && getComputedStyle(el).visibility === 'visible';
}

// showModal makes the underlying page inert and restores the opener on close.
// Recompute the ends at each Tab because form fields can arrive asynchronously.
export function ModalDialog({ className, children, onDismiss, label, labelledBy }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    return () => dialog.close();
  }, []);

  function cycle(event: KeyboardEvent<HTMLDialogElement>) {
    if (event.key !== 'Tab' || event.defaultPrevented || event.ctrlKey || event.altKey || event.metaKey) return;
    const elements = Array.from(event.currentTarget.querySelectorAll<HTMLElement>(controls)).filter(canTabTo);
    if (!elements.length) { event.preventDefault(); return; }
    const first = elements[0], last = elements[elements.length - 1];
    if (event.target === event.currentTarget || event.target === (event.shiftKey ? first : last)) {
      event.preventDefault();
      (event.shiftKey ? last : first).focus();
    }
  }

  return <dialog ref={ref} className={className} aria-modal="true" aria-labelledby={labelledBy} aria-label={label}
    onKeyDown={cycle}
    onCancel={event => { event.preventDefault(); onDismiss(); }}
    onClick={event => { if (event.target === event.currentTarget) onDismiss(); }}>
    {children}
  </dialog>;
}
