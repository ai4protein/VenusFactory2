import type { SyntheticEvent } from 'react';

type DialogEvent = SyntheticEvent<HTMLDialogElement>;

/** For a persistent <dialog> whose open state is controlled by React. */
export function controlledDialogEvents(dismiss: () => void) {
  return {
    onCancel(event: DialogEvent) {
      // Update the owner on Escape so the opener works again immediately.
      event.preventDefault();
      dismiss();
    },
    onClose(event: DialogEvent) {
      // A queued close event can arrive after the same dialog has reopened.
      if (!event.currentTarget.open) dismiss();
    },
    onClick(event: DialogEvent) {
      if (event.target === event.currentTarget) dismiss();
    },
  };
}
