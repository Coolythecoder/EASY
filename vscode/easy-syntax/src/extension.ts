import * as path from "path";
import * as vscode from "vscode";
import { runEasyCommand } from "./cli";
import {
  EASY_BYTECODE_EXTENSION,
  EASY_BYTECODE_LANGUAGE_ID,
  EASY_DISPLAY_NAME,
  EASY_SOURCE_EXTENSION,
  EASY_SOURCE_LANGUAGE_ID,
} from "./constants";
import { ValidationIssue, validateEasyBytecodeText } from "./easycValidator";

const DEBOUNCE_MS = 300;

let diagnostics: vscode.DiagnosticCollection;
let output: vscode.OutputChannel;
const validationTimers = new Map<string, NodeJS.Timeout>();

export function activate(context: vscode.ExtensionContext): void {
  diagnostics = vscode.languages.createDiagnosticCollection("easylang");
  output = vscode.window.createOutputChannel("E@SY");
  context.subscriptions.push(diagnostics, output);

  context.subscriptions.push(
    vscode.commands.registerCommand("easylang.validateCurrentFile", validateCurrentFile),
    vscode.commands.registerCommand("easylang.runCurrentFile", runCurrentFile),
    vscode.commands.registerCommand("easylang.buildCurrentFile", buildCurrentFile),
    vscode.commands.registerCommand("easylang.openFileTypeDocs", () => openFileTypeDocs(context)),
    vscode.workspace.onDidOpenTextDocument((document) => {
      if (settingEnabled("validateBytecodeOnOpen")) {
        validateDocumentIfBytecode(document);
      }
    }),
    vscode.workspace.onDidSaveTextDocument((document) => {
      if (settingEnabled("validateBytecodeOnSave")) {
        validateDocumentIfBytecode(document);
      }
    }),
    vscode.workspace.onDidChangeTextDocument((event) => {
      if (settingEnabled("validateBytecodeOnChange")) {
        debounceValidate(event.document);
      }
    }),
    vscode.workspace.onDidCloseTextDocument((document) => diagnostics.delete(document.uri)),
  );

  for (const document of vscode.workspace.textDocuments) {
    if (settingEnabled("validateBytecodeOnOpen")) {
      validateDocumentIfBytecode(document);
    }
  }
}

export function deactivate(): void {
  for (const timer of validationTimers.values()) {
    clearTimeout(timer);
  }
  validationTimers.clear();
}

async function validateCurrentFile(): Promise<void> {
  const document = activeDocument();
  if (!document) {
    return;
  }

  if (isBytecodeDocument(document)) {
    const ok = validateBytecodeDocument(document, true);
    if (ok) {
      void vscode.window.showInformationMessage(`${EASY_DISPLAY_NAME} compiled file is valid.`);
    }
    return;
  }

  if (isSourceDocument(document)) {
    void vscode.window.showInformationMessage(
      `${EASY_DISPLAY_NAME} source validation is not available as a separate editor command yet. Use E@SY: Build Current File to compile and check it.`,
    );
    return;
  }

  void vscode.window.showInformationMessage(`Open a ${EASY_SOURCE_EXTENSION} or ${EASY_BYTECODE_EXTENSION} file first.`);
}

async function runCurrentFile(): Promise<void> {
  const document = activeDocument();
  if (!document || !ensureSavedDocument(document)) {
    return;
  }

  if (isBytecodeDocument(document)) {
    if (!validateBytecodeDocument(document, true)) {
      void vscode.window.showErrorMessage(`Refusing to run invalid ${EASY_DISPLAY_NAME} compiled file.`);
      return;
    }
    await runEasyCommand("exec", document.uri.fsPath, "runArgs", output);
    return;
  }

  if (isSourceDocument(document)) {
    await runEasyCommand("run", document.uri.fsPath, "runArgs", output);
    return;
  }

  void vscode.window.showInformationMessage(`Open a ${EASY_SOURCE_EXTENSION} or ${EASY_BYTECODE_EXTENSION} file first.`);
}

async function buildCurrentFile(): Promise<void> {
  const document = activeDocument();
  if (!document || !ensureSavedDocument(document)) {
    return;
  }

  if (!isSourceDocument(document)) {
    void vscode.window.showInformationMessage(`Build is only available for ${EASY_SOURCE_EXTENSION} source files.`);
    return;
  }

  await runEasyCommand("compile", document.uri.fsPath, "buildArgs", output);
}

async function openFileTypeDocs(context: vscode.ExtensionContext): Promise<void> {
  const readme = vscode.Uri.file(path.join(context.extensionPath, "README.md"));
  await vscode.commands.executeCommand("markdown.showPreview", readme);
}

function validateDocumentIfBytecode(document: vscode.TextDocument): boolean {
  if (!isBytecodeDocument(document)) {
    return false;
  }
  return validateBytecodeDocument(document, false);
}

function validateBytecodeDocument(document: vscode.TextDocument, showOutput: boolean): boolean {
  const result = validateEasyBytecodeText(document.getText());
  diagnostics.set(document.uri, [
    ...result.errors.map((issue) => issueToDiagnostic(document, issue, vscode.DiagnosticSeverity.Error)),
    ...result.warnings.map((issue) => issueToDiagnostic(document, issue, vscode.DiagnosticSeverity.Warning)),
  ]);

  if (showOutput) {
    output.show(true);
    output.appendLine("");
    output.appendLine(`> ${EASY_DISPLAY_NAME} validate: ${document.uri.fsPath}`);
    for (const issue of result.errors) {
      output.appendLine(`error: ${issue.message}`);
    }
    for (const issue of result.warnings) {
      output.appendLine(`warning: ${issue.message}`);
    }
    if (result.ok) {
      output.appendLine(`${EASY_DISPLAY_NAME} compiled file header is valid.`);
    }
  }

  return result.ok;
}

function issueToDiagnostic(
  document: vscode.TextDocument,
  issue: ValidationIssue,
  severity: vscode.DiagnosticSeverity,
): vscode.Diagnostic {
  const diagnostic = new vscode.Diagnostic(findRange(document, issue.path), issue.message, severity);
  diagnostic.source = EASY_DISPLAY_NAME;
  return diagnostic;
}

function findRange(document: vscode.TextDocument, issuePath?: string): vscode.Range {
  const text = document.getText();
  if (issuePath) {
    const field = issuePath.split(".")[0];
    const fieldMatch = new RegExp(`"${escapeRegExp(field)}"\\s*:`).exec(text);
    if (fieldMatch && fieldMatch.index !== undefined) {
      const start = document.positionAt(fieldMatch.index);
      const end = document.positionAt(fieldMatch.index + fieldMatch[0].length);
      return new vscode.Range(start, end);
    }
  }
  const firstLine = document.lineAt(0);
  return firstLine.range.isEmpty ? new vscode.Range(0, 0, 0, 1) : firstLine.range;
}

function debounceValidate(document: vscode.TextDocument): void {
  if (!isBytecodeDocument(document)) {
    return;
  }
  const key = document.uri.toString();
  const existing = validationTimers.get(key);
  if (existing) {
    clearTimeout(existing);
  }
  validationTimers.set(
    key,
    setTimeout(() => {
      validationTimers.delete(key);
      validateBytecodeDocument(document, false);
    }, DEBOUNCE_MS),
  );
}

function activeDocument(): vscode.TextDocument | undefined {
  return vscode.window.activeTextEditor?.document;
}

function ensureSavedDocument(document: vscode.TextDocument): boolean {
  if (document.uri.scheme !== "file") {
    void vscode.window.showInformationMessage(`Save the ${EASY_DISPLAY_NAME} file before running commands.`);
    return false;
  }
  return true;
}

function isSourceDocument(document: vscode.TextDocument): boolean {
  return document.languageId === EASY_SOURCE_LANGUAGE_ID || document.uri.fsPath.toLowerCase().endsWith(EASY_SOURCE_EXTENSION);
}

function isBytecodeDocument(document: vscode.TextDocument): boolean {
  return (
    document.languageId === EASY_BYTECODE_LANGUAGE_ID ||
    document.uri.fsPath.toLowerCase().endsWith(EASY_BYTECODE_EXTENSION)
  );
}

function settingEnabled(name: string): boolean {
  return vscode.workspace.getConfiguration("easylang").get<boolean>(name, true);
}

function escapeRegExp(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}
