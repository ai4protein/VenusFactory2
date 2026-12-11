import { useRef, useState, type ChangeEvent } from "react";

type Options = {
  clear: () => void;
  setError: (message: string) => void;
  upload: (file: File) => Promise<void>;
  example: () => Promise<void>;
  uploadError: string;
  exampleError: string;
};

export function useToolFileSelection({ clear, setError, upload, example, uploadError, exampleError }: Options) {
  const lock = useRef(false);
  const [preparingInput, setPreparingInput] = useState(false);

  async function replace(load: () => Promise<void>, fallback: string) {
    if (lock.current) return false;
    lock.current = true;
    setPreparingInput(true);
    clear();
    setError("");
    try {
      await load();
      return true;
    } catch (error) {
      clear();
      setError(error instanceof Error ? error.message : fallback);
      return false;
    } finally {
      lock.current = false;
      setPreparingInput(false);
    }
  }

  async function onUpload(event: ChangeEvent<HTMLInputElement>) {
    const input = event.currentTarget;
    const file = input.files?.[0];
    if (file && !(await replace(() => upload(file), uploadError))) {
      input.value = "";
    }
  }

  return { preparingInput, onUpload, onUseExample: () => replace(example, exampleError) };
}
