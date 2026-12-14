import { toNestErrors, validateFieldsNatively } from "@hookform/resolvers";
import {
  appendErrors,
  type FieldError,
  type FieldValues,
  type Resolver,
} from "react-hook-form";
import type { z } from "zod";

type ZodIssue = NonNullable<
  Awaited<ReturnType<z.ZodType["safeParseAsync"]>>["error"]
>["issues"][number];

/** Map Zod v4 `.issues` (and nested union branches) into React Hook Form field errors. */
function mapZodIssues(
  issues: ReadonlyArray<ZodIssue>,
  validateAllFieldCriteria: boolean
): Record<string, FieldError> {
  const errors: Record<string, FieldError> = {};
  const queue: ZodIssue[] = [...issues];

  while (queue.length > 0) {
    const issue = queue.shift()!;
    const path = issue.path.map((segment) => String(segment)).join(".");

    if (!errors[path]) {
      if (
        issue.code === "invalid_union" &&
        "errors" in issue &&
        Array.isArray(issue.errors)
      ) {
        const unionBranches = issue.errors as ZodIssue[][];
        const firstBranchIssue = unionBranches[0]?.[0];
        if (firstBranchIssue) {
          errors[path] = {
            message: firstBranchIssue.message,
            type: firstBranchIssue.code,
          };
        }
        for (const branch of unionBranches) {
          if (Array.isArray(branch)) {
            queue.push(...branch);
          }
        }
      } else {
        errors[path] = {
          message: issue.message,
          type: issue.code,
        };
      }
    }

    if (validateAllFieldCriteria) {
      const prevTypes = errors[path]?.types;
      const existingMsg = prevTypes?.[issue.code];
      errors[path] = appendErrors(
        path,
        validateAllFieldCriteria,
        errors,
        issue.code,
        existingMsg
          ? ([] as string[]).concat(existingMsg as string, issue.message)
          : issue.message
      ) as FieldError;
    }
  }

  return errors;
}

/** React Hook Form resolver compatible with installed Zod 4 schemas and `@hookform/resolvers` helpers. */
export function zodResolver<TFieldValues extends FieldValues>(
  schema: z.ZodType<TFieldValues>
): Resolver<TFieldValues> {
  return async (values, _context, options) => {
    const result = await schema.safeParseAsync(values);

    if (result.success) {
      if (options.shouldUseNativeValidation) {
        validateFieldsNatively({}, options);
      }
      return {
        values: result.data,
        errors: {},
      };
    }

    const fieldErrors = mapZodIssues(
      result.error.issues,
      !options.shouldUseNativeValidation && options.criteriaMode === "all"
    );

    return {
      values: {},
      errors: toNestErrors(fieldErrors, options),
    };
  };
}
