import {
  EASY_BYTECODE_MAGIC,
  EASY_DISPLAY_NAME,
  SUPPORTED_EASY_BYTECODE_VERSIONS,
} from "./constants";

export interface ValidationPosition {
  line: number;
  character: number;
}

export interface ValidationIssue {
  message: string;
  path?: string;
  position?: ValidationPosition;
}

export interface ValidationResult {
  ok: boolean;
  errors: ValidationIssue[];
  warnings: ValidationIssue[];
}

function error(message: string, path?: string): ValidationIssue {
  return { message, path };
}

function warning(message: string, path?: string): ValidationIssue {
  return { message, path };
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isStringArray(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((item) => typeof item === "string");
}

export function validateEasyBytecodeText(text: string): ValidationResult {
  const errors: ValidationIssue[] = [];
  const warnings: ValidationIssue[] = [];
  let data: unknown;

  try {
    data = JSON.parse(text);
  } catch {
    errors.push(error(`The ${EASY_DISPLAY_NAME} compiled file is not valid JSON.`));
    return { ok: false, errors, warnings };
  }

  if (!isPlainObject(data)) {
    errors.push(error(`This is not a valid ${EASY_DISPLAY_NAME} compiled file.`));
    return { ok: false, errors, warnings };
  }

  if (!Object.prototype.hasOwnProperty.call(data, "magic")) {
    errors.push(error(`The ${EASY_DISPLAY_NAME} compiled file is missing the required magic field.`, "magic"));
  } else if (data.magic !== EASY_BYTECODE_MAGIC) {
    errors.push(
      error(`This is not an ${EASY_DISPLAY_NAME} compiled file. Expected magic value ${EASY_BYTECODE_MAGIC}.`, "magic"),
    );
  }

  if (!Object.prototype.hasOwnProperty.call(data, "version")) {
    errors.push(error(`The ${EASY_DISPLAY_NAME} compiled file is damaged or incomplete: missing version.`, "version"));
  } else if (typeof data.version !== "string") {
    errors.push(error(`The ${EASY_DISPLAY_NAME} compiled file is damaged or incomplete: version must be a string.`, "version"));
  } else if (!SUPPORTED_EASY_BYTECODE_VERSIONS.includes(data.version)) {
    errors.push(error(`Unsupported ${EASY_DISPLAY_NAME} bytecode version.`, "version"));
  }

  if (!Object.prototype.hasOwnProperty.call(data, "constants")) {
    warnings.push(warning(`The ${EASY_DISPLAY_NAME} compiled file may be incomplete: constants is missing.`, "constants"));
  } else if (!Array.isArray(data.constants)) {
    errors.push(error(`The ${EASY_DISPLAY_NAME} compiled file is damaged or incomplete: constants must be an array.`, "constants"));
  }

  if (!Object.prototype.hasOwnProperty.call(data, "instructions")) {
    warnings.push(warning(`The ${EASY_DISPLAY_NAME} compiled file may be incomplete: instructions is missing.`, "instructions"));
  } else if (!Array.isArray(data.instructions)) {
    errors.push(error(`The ${EASY_DISPLAY_NAME} compiled file is damaged or incomplete: instructions must be an array.`, "instructions"));
  }

  if (Object.prototype.hasOwnProperty.call(data, "source_lines") && !isStringArray(data.source_lines)) {
    errors.push(error(`The ${EASY_DISPLAY_NAME} compiled file is damaged or incomplete: source_lines must be an array of strings.`, "source_lines"));
  }

  if (Object.prototype.hasOwnProperty.call(data, "has_game") && typeof data.has_game !== "boolean") {
    errors.push(error(`The ${EASY_DISPLAY_NAME} compiled file is damaged or incomplete: has_game must be a boolean.`, "has_game"));
  }

  if (Object.prototype.hasOwnProperty.call(data, "game") && !isPlainObject(data.game)) {
    errors.push(error(`The ${EASY_DISPLAY_NAME} compiled file is damaged or incomplete: game must be an object.`, "game"));
  }

  if (Object.prototype.hasOwnProperty.call(data, "input_actions")) {
    if (!isPlainObject(data.input_actions)) {
      errors.push(error(`The ${EASY_DISPLAY_NAME} compiled file is damaged or incomplete: input_actions must be an object.`, "input_actions"));
    } else {
      for (const [action, keys] of Object.entries(data.input_actions)) {
        if (!isStringArray(keys)) {
          errors.push(
            error(
              `The ${EASY_DISPLAY_NAME} compiled file is damaged or incomplete: input action '${action}' must be an array of strings.`,
              `input_actions.${action}`,
            ),
          );
        }
      }
    }
  }

  return { ok: errors.length === 0, errors, warnings };
}
