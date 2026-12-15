import { z } from "zod";

export const loginSchema = z.object({
  email: z.string().trim().email("Enter a valid email address."),
  password: z.string().min(1, "Password is required."),
});

export const changePasswordSchema = z
  .object({
    current_password: z.string().min(1, "Current temporary password is required."),
    new_password: z
      .string()
      .min(12, "New password must be at least 12 characters.")
      .max(72, "New password must be 72 characters or fewer.")
      .refine(
        (val) => {
          const classes = [
            /[a-z]/.test(val),
            /[A-Z]/.test(val),
            /\d/.test(val),
            /[^A-Za-z0-9]/.test(val),
          ].filter(Boolean).length;
          return classes >= 3;
        },
        "New password must include at least three of: lowercase, uppercase, digit, symbol."
      ),
    confirm_password: z.string().min(1, "Confirm your new password."),
  })
  .refine((data) => data.new_password === data.confirm_password, {
    path: ["confirm_password"],
    message: "New passwords do not match.",
  });

export type LoginFormValues = z.infer<typeof loginSchema>;
export type ChangePasswordFormValues = z.infer<typeof changePasswordSchema>;
