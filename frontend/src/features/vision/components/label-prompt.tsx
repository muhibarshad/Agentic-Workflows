"use client";

import { Search, X } from "lucide-react";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

interface LabelPromptProps {
  labels: string[];
  onChange: (labels: string[]) => void;
  disabled?: boolean;
}

/** Kuch example prompts — user ko turant idea deti hain ke yeh open-vocabulary hai. */
const SUGGESTIONS = ["my phone", "coffee cup", "keyboard", "glasses", "water bottle"];

/**
 * Open-vocabulary prompt input.
 *
 * Model kisi fixed class list tak mehdood nahi (COCO ke 80 classes nahi) —
 * "red water bottle" jaisi koi bhi free-text cheez chalti hai. UI ko yeh baat
 * zahir karni chahiye, isliye suggestions bhi rozmarra ki cheezein hain.
 *
 * Backend har label ko prompt mein daalta hai, aur zyada labels = slower
 * inference, isliye 10 par cap hai (server bhi yehi enforce karta hai).
 */
const MAX_LABELS = 10;

export function LabelPrompt({ labels, onChange, disabled }: LabelPromptProps) {
  const [draft, setDraft] = useState("");

  const addLabel = (value: string) => {
    const cleaned = value.trim();
    if (!cleaned || labels.length >= MAX_LABELS) return;
    // Case-insensitive duplicate check — "Phone" aur "phone" ek hi cheez hai.
    if (labels.some((l) => l.toLowerCase() === cleaned.toLowerCase())) {
      setDraft("");
      return;
    }
    onChange([...labels, cleaned]);
    setDraft("");
  };

  return (
    <div className="space-y-3">
      <Label htmlFor="detection-prompt">What should I look for?</Label>

      <form
        onSubmit={(event) => {
          event.preventDefault();
          addLabel(draft);
        }}
        className="flex gap-2"
      >
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            id="detection-prompt"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            placeholder="e.g. my phone"
            disabled={disabled || labels.length >= MAX_LABELS}
            className="pl-9"
            autoComplete="off"
          />
        </div>
        <Button
          type="submit"
          disabled={disabled || !draft.trim() || labels.length >= MAX_LABELS}
        >
          Add
        </Button>
      </form>

      {labels.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {labels.map((label) => (
            <Badge key={label} variant="secondary" className="gap-1 py-1 pl-3 pr-1">
              {label}
              <button
                type="button"
                onClick={() => onChange(labels.filter((l) => l !== label))}
                disabled={disabled}
                className="rounded-full p-0.5 transition-colors hover:bg-background/80 disabled:opacity-50"
                aria-label={`Remove ${label}`}
              >
                <X className="size-3" />
              </button>
            </Badge>
          ))}
        </div>
      )}

      {labels.length === 0 && (
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs text-muted-foreground">Try:</span>
          {SUGGESTIONS.map((suggestion) => (
            <button
              key={suggestion}
              type="button"
              onClick={() => addLabel(suggestion)}
              disabled={disabled}
              className="rounded-full border px-2.5 py-1 text-xs text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground disabled:opacity-50"
            >
              {suggestion}
            </button>
          ))}
        </div>
      )}

      {labels.length >= MAX_LABELS && (
        <p className="text-xs text-muted-foreground">
          Maximum of {MAX_LABELS} labels — more labels means slower detection.
        </p>
      )}
    </div>
  );
}
