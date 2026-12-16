/** A choice under a word of the sentence (WordChoices): a radio, or an action that does something at once. */
export type Choice = { value: any, label: string, desc?: string, montcs?: boolean }  // montcs: one of MontCS's own looks
export type Action = { label: string, desc?: string, run: () => void }
