import { spawn } from "child_process";
import * as path from "path";
import * as vscode from "vscode";
import { EASY_DISPLAY_NAME } from "./constants";

export type EasyCliCommand = "run" | "compile" | "exec";

export function configuredExecutable(): string {
  const config = vscode.workspace.getConfiguration("easylang");
  const executablePath = config.get<string>("executablePath", "").trim();
  return executablePath || "easylang";
}

export async function runEasyCommand(
  command: EasyCliCommand,
  filePath: string,
  extraArgSetting: "runArgs" | "buildArgs",
  output: vscode.OutputChannel,
): Promise<number> {
  const config = vscode.workspace.getConfiguration("easylang");
  const executable = configuredExecutable();
  const extraArgs = config.get<string[]>(extraArgSetting, []);
  const args = [command, filePath, ...extraArgs];
  const cwd = path.dirname(filePath);
  const trace = config.get<string>("trace", "off");

  output.show(true);
  output.appendLine("");
  output.appendLine(`> ${EASY_DISPLAY_NAME} ${command}: ${filePath}`);
  if (trace !== "off") {
    output.appendLine(`[trace] executable: ${executable}`);
    output.appendLine(`[trace] arguments: ${JSON.stringify(args)}`);
    output.appendLine(`[trace] working directory: ${cwd}`);
  }

  return new Promise((resolve) => {
    const child = spawn(executable, args, {
      cwd,
      shell: false,
      windowsHide: true,
    });

    child.stdout.on("data", (data: Buffer) => output.append(data.toString()));
    child.stderr.on("data", (data: Buffer) => output.append(data.toString()));

    child.on("error", (spawnError: NodeJS.ErrnoException) => {
      const message =
        spawnError.code === "ENOENT"
          ? `${EASY_DISPLAY_NAME} executable was not found. Set easylang.executablePath to easy.exe, easylang, or another launcher on your PATH.`
          : `${EASY_DISPLAY_NAME} failed to start: ${spawnError.message}`;
      output.appendLine(message);
      void vscode.window.showErrorMessage(message);
      resolve(1);
    });

    child.on("close", (code) => {
      const exitCode = code ?? 1;
      output.appendLine(`${EASY_DISPLAY_NAME} ${command} exited with code ${exitCode}.`);
      resolve(exitCode);
    });
  });
}
