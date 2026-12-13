import { z } from "zod";

export const sopCreateSchema = z.object({
  sop_code: z
    .string()
    .trim()
    .regex(/^[A-Z]{2,10}-\d{3}$/, "Use controlled code format like MW-001."),
  title: z
    .string()
    .trim()
    .min(3, "Title must be at least 3 characters.")
    .max(200, "Title must be 200 characters or fewer."),
  owner_department: z
    .string()
    .trim()
    .min(2, "Owner department must be at least 2 characters.")
    .max(150, "Owner department must be 150 characters or fewer."),
});

export const sopVersionBranchSchema = z.object({
  version_number: z
    .string()
    .trim()
    .min(1, "Version number is required (e.g., 1.1).")
    .max(30),
  effective_date: z.string().optional().default(""),
  review_date: z.string().optional().default(""),
  change_summary: z.string().max(500).optional().default(""),
});

export const sopReferenceSchema = z.object({
  title: z.string().trim().min(2, "Reference title is required.").max(300),
  publisher: z.string().trim().min(2, "Publisher is required.").max(200),
  publication_date: z.string().max(50).optional().default(""),
  url: z.string().max(500).optional().default(""),
  exact_location: z
    .string()
    .trim()
    .min(1, "Specify exact page, section, or clause.")
    .max(200),
});

export const sopLifecycleCommentSchema = z.object({
  comment: z
    .string()
    .trim()
    .min(3, "Lifecycle comment must be at least 3 characters.")
    .max(1000),
});

export type SOPCreateFormValues = z.infer<typeof sopCreateSchema>;
export type SOPVersionBranchFormValues = z.infer<typeof sopVersionBranchSchema>;
export type SOPReferenceFormValues = z.infer<typeof sopReferenceSchema>;
export type SOPLifecycleCommentValues = z.infer<typeof sopLifecycleCommentSchema>;
