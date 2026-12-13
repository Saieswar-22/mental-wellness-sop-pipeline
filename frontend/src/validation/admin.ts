import { z } from "zod";

export const userCreateSchema = z.object({
  email: z.string().trim().email("Valid email address is required."),
  full_name: z.string().trim().min(2, "Full name is required.").max(150),
  password: z.string().min(8, "Password must be at least 8 characters."),
  role: z.enum(["administrator", "incident_operator", "reviewer", "auditor"]),
});

export const settingUpdateSchema = z.object({
  key: z
    .string()
    .trim()
    .min(2, "Setting key is required.")
    .max(100)
    .regex(/^[a-z0-9_.-]+$/i, "Use letters, numbers, underscores, dots, or hyphens."),
  value: z.string().trim().min(1, "Value is required.").max(500),
  description: z.string().max(300).optional().default(""),
});

export type UserCreateFormValues = z.infer<typeof userCreateSchema>;
export type SettingUpdateFormValues = z.infer<typeof settingUpdateSchema>;
