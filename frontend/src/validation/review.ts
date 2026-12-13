import { z } from "zod";

export const reviewDecisionSchema = z.object({
  decision: z.enum(["approve", "reject", "request_revision"]),
  rationale: z
    .string()
    .trim()
    .min(5, "Mandatory review rationale must be at least 5 characters.")
    .max(2000, "Rationale must be 2,000 characters or fewer."),
  review_notes: z.string().max(3000, "Notes must be 3,000 characters or fewer.").optional().default(""),
});

export type ReviewDecisionFormValues = z.infer<typeof reviewDecisionSchema>;
