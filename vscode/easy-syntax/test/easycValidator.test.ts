import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { validateEasyBytecodeText } from "../src/easycValidator";

const fixturesRoot = path.resolve(__dirname, "../../test/fixtures");
const extensionRoot = path.resolve(__dirname, "../..");

function fixture(name: string): string {
  return fs.readFileSync(path.join(fixturesRoot, name), "utf8");
}

test("valid header-only easyc is accepted", () => {
  const result = validateEasyBytecodeText('{"magic":"EASYBC","version":"0.1"}');

  assert.equal(result.ok, true);
  assert.equal(result.errors.length, 0);
});

test("valid runtime-shaped easyc fixture is accepted", () => {
  const result = validateEasyBytecodeText(fixture("valid.easyc"));

  assert.equal(result.ok, true);
  assert.equal(result.errors.length, 0);
});

test("malformed JSON is rejected", () => {
  const result = validateEasyBytecodeText(fixture("invalid-malformed.easyc"));

  assert.equal(result.ok, false);
  assert.match(result.errors[0].message, /not valid JSON/);
});

test("missing magic is rejected", () => {
  const result = validateEasyBytecodeText(fixture("invalid-missing-magic.easyc"));

  assert.equal(result.ok, false);
  assert.match(result.errors[0].message, /missing the required magic field/);
});

test("wrong magic is rejected", () => {
  const result = validateEasyBytecodeText(fixture("invalid-wrong-magic.easyc"));

  assert.equal(result.ok, false);
  assert.match(result.errors[0].message, /Expected magic value EASYBC/);
});

test("missing version is rejected", () => {
  const result = validateEasyBytecodeText('{"magic":"EASYBC"}');

  assert.equal(result.ok, false);
  assert.match(result.errors[0].message, /missing version/);
});

test("non-string version is rejected", () => {
  const result = validateEasyBytecodeText('{"magic":"EASYBC","version":1}');

  assert.equal(result.ok, false);
  assert.match(result.errors[0].message, /version must be a string/);
});

test("unsupported version is rejected", () => {
  const result = validateEasyBytecodeText('{"magic":"EASYBC","version":"999"}');

  assert.equal(result.ok, false);
  assert.match(result.errors[0].message, /Unsupported E@SY bytecode version/);
});

test("package contributes E@SY source and bytecode languages", () => {
  const packageJson = JSON.parse(fs.readFileSync(path.join(extensionRoot, "package.json"), "utf8"));

  assert.equal(packageJson.name, "easylang-vscode");
  assert.ok(packageJson.activationEvents.includes("onLanguage:easylang"));
  assert.ok(packageJson.activationEvents.includes("onLanguage:easylang-bytecode"));

  const languages = packageJson.contributes.languages;
  assert.ok(
    languages.some(
      (language: { id: string; extensions: string[] }) =>
        language.id === "easylang" && language.extensions.includes(".easy"),
    ),
  );
  assert.ok(
    languages.some(
      (language: { id: string; extensions: string[] }) =>
        language.id === "easylang-bytecode" && language.extensions.includes(".easyc"),
    ),
  );

  const grammars = packageJson.contributes.grammars;
  assert.ok(grammars.some((grammar: { scopeName: string }) => grammar.scopeName === "source.easylang"));
  assert.ok(
    grammars.some((grammar: { scopeName: string }) => grammar.scopeName === "source.easylang-bytecode"),
  );

  const commands = packageJson.contributes.commands.map((command: { command: string }) => command.command);
  assert.ok(commands.includes("easylang.validateCurrentFile"));
  assert.ok(commands.includes("easylang.runCurrentFile"));
  assert.ok(commands.includes("easylang.buildCurrentFile"));
  assert.ok(commands.includes("easylang.openFileTypeDocs"));
});
