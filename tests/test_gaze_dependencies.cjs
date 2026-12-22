// SPDX-License-Identifier: Apache-2.0
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { test } = require('node:test');
const preset = require('../gaze-releases.json');
const config = require('../renovate.json');
const globalConfig = require('../renovate-config.js');
const goPreset = require('../go-toolchain-patches.json');

const workflowPath = '.github/workflows/reusable_crapload_analysis.yml';
const documentationPath = 'docs/WORKFLOW_DEPENDENCIES.md';
const makeManager = preset.customManagers[0];
const workflowManager = config.customManagers.find(
  ({ depNameTemplate }) => depNameTemplate === 'unbound-force/gaze',
);

function dependencies(manager, content) {
  return manager.matchStrings.flatMap((pattern) => (
    [...content.matchAll(new RegExp(pattern, 'g'))]
      .map(({ groups }) => groups.currentValue)
  ));
}

test('the workflow pin is a single annotated stable release', () => {
  const content = fs.readFileSync(path.join(__dirname, '..', workflowPath), 'utf8');
  assert.equal(dependencies(workflowManager, content).length, 1);
});

for (const assignment of ['GAZE_VERSION ?= v1.2.3', 'GAZE_VERSION?=v1.2.3']) {
  test(`extracts the Makefile convention: ${assignment}`, () => {
    assert.deepEqual(dependencies(makeManager, assignment), ['v1.2.3']);
    assert.deepEqual(dependencies(makeManager, `# comment\r\n${assignment}\t# pin\r\n`), ['v1.2.3']);
  });
}

for (const value of ['latest', 'main', 'v1.2', 'v1.2.3-rc.1', 'v1.2.3+build', '$(VERSION)']) {
  test(`ignores unmanaged Makefile and workflow values: ${value}`, () => {
    assert.deepEqual(dependencies(makeManager, `GAZE_VERSION ?= ${value}\n`), []);
    assert.deepEqual(dependencies(
      workflowManager,
      `  # renovate: depName=unbound-force/gaze\n  default: "${value}"\n`,
    ), []);
  });
}

test('ignores comments, recipe text, other variables, and unannotated defaults', () => {
  for (const content of [
    '# GAZE_VERSION ?= v1.2.3\n',
    '\tGAZE_VERSION ?= v1.2.3\n',
    'OTHER_GAZE_VERSION ?= v1.2.3\n',
    'GAZE_VERSION := v1.2.3\n',
    'GAZE_VERSION ?= v1.2.3 extra\n',
  ]) {
    assert.deepEqual(dependencies(makeManager, content), []);
  }
  assert.deepEqual(dependencies(workflowManager, '  default: "v1.2.3"\n'), []);
  assert.deepEqual(dependencies(
    workflowManager,
    '  # renovate: depName=other/gaze\n  default: "v1.2.3"\n',
  ), []);
});

test('only matches the root Makefile and exact org-infra workflow/documentation paths', () => {
  for (const [manager, expected, rejected] of [
    [
      makeManager,
      ['Makefile'],
      ['sub/Makefile', 'Makefile.inc', 'GNUmakefile', workflowPath, documentationPath],
    ],
    [
      workflowManager,
      [workflowPath, documentationPath],
      [
        'Makefile', `copy/${workflowPath}`, '.github/workflows/ci_crapload.yml',
        `copy/${documentationPath}`, 'docs/OTHER.md',
      ],
    ],
  ]) {
    const matches = (file) => manager.managerFilePatterns.some(
      (pattern) => new RegExp(pattern.slice(1, -1)).test(file),
    );
    for (const file of expected) assert.equal(matches(file), true);
    for (const file of rejected) assert.equal(matches(file), false);
  }
  // Downstream tokens cannot edit workflows, so that manager stays local.
  assert.equal(preset.customManagers.length, 1);
});

test('replaces only the currentValue capture and preserves neighboring fields', () => {
  for (const [manager, content] of [
    [makeManager, '# header\r\nGAZE_VERSION ?= v1.2.3 # reviewed\r\nOTHER := v1.2.3\r\n'],
    [workflowManager, '  # renovate: depName=unbound-force/gaze\r\n  default: "v1.2.3"\r\n  other: v1.2.3\r\n'],
  ]) {
    const regex = new RegExp(manager.matchStrings[0], 'g');
    const matches = [...content.matchAll(regex)];
    assert.equal(matches.length, 1);
    assert.equal(matches[0].groups.currentValue, 'v1.2.3');
    const updated = content.replace(regex, (match, ...args) => (
      match.replace(args.at(-1).currentValue, 'v9.8.7')
    ));
    assert.deepEqual(dependencies(manager, updated), ['v9.8.7']);
    assert.equal(updated.replace('v9.8.7', 'v1.2.3'), content);
    assert.equal(updated.includes('v1.2.3'), true);
  }
});

test('updates production and the example together, preserving surrounding content', () => {
  const root = path.join(__dirname, '..');
  const workflow = fs.readFileSync(path.join(root, workflowPath), 'utf8');
  const documentation = fs.readFileSync(path.join(root, documentationPath), 'utf8');
  const [currentValue] = dependencies(workflowManager, workflow);
  assert.deepEqual(dependencies(workflowManager, documentation), [currentValue]);
  for (const newValue of ['v2.10.0', 'v3.0.0']) {
    for (const content of [workflow, documentation]) {
      let updated = content;
      for (const pattern of workflowManager.matchStrings) {
        updated = updated.replace(new RegExp(pattern, 'g'), (match, ...args) => (
          match.replace(args.at(-1).currentValue, newValue)
        ));
      }
      assert.deepEqual(dependencies(workflowManager, updated), [newValue]);
      assert.equal(updated.replace(newValue, currentValue), content);
    }
  }
});

test('the documentation pin requires its exact annotation and a stable value', () => {
  const annotation = '# renovate: depName=unbound-force/gaze';
  for (const newline of ['\n', '\r\n']) {
    assert.deepEqual(dependencies(
      workflowManager,
      `${annotation}${newline}GAZE_VERSION ?= v2.9.0 # reviewed${newline}`,
    ), ['v2.9.0']);
  }
  for (const content of [
    'GAZE_VERSION ?= v2.9.0\n',
    '# renovate: depName=other/gaze\nGAZE_VERSION ?= v2.9.0\n',
    `${annotation}\nOTHER_GAZE_VERSION ?= v2.9.0\n`,
    `${annotation}\nGAZE_VERSION := v2.9.0\n`,
    ...['latest', 'v2.9.0-rc.1', 'v2.9', '$(VERSION)', 'v2.9.0 extra']
      .map((value) => `${annotation}\nGAZE_VERSION ?= ${value}\n`),
  ]) {
    assert.deepEqual(dependencies(workflowManager, content), []);
  }
  assert.equal(workflowManager.depNameTemplate, makeManager.depNameTemplate);
  assert.equal(workflowManager.matchStringsStrategy ?? 'any', 'any');
});

test('the composed global presets enable Go and regex without changing Go ownership', () => {
  assert.deepEqual(globalConfig.globalExtends, [
    'github>complytime/org-infra:go-toolchain-patches',
    'github>complytime/org-infra:gaze-releases',
  ]);
  assert.deepEqual(preset.enabledManagers, ['gomod', 'custom.regex']);
  assert.deepEqual(goPreset.enabledManagers, ['gomod']);
  assert.deepEqual(config.enabledManagers, ['custom.regex']);
  assert.equal(goPreset.packageRules[0].enabled, false);
  assert.deepEqual(goPreset.packageRules[1].matchDepNames, ['go']);
  assert.deepEqual(goPreset.packageRules[2].matchUpdateTypes, ['minor', 'major']);
  assert.equal(goPreset.packageRules[2].enabled, false);
});

test('published Gaze releases require separate review, including major releases', () => {
  for (const manager of [makeManager, workflowManager]) {
    assert.equal(manager.depNameTemplate, 'unbound-force/gaze');
    assert.equal(manager.datasourceTemplate, 'github-releases');
    assert.equal(manager.versioningTemplate, 'semver');
  }
  const rule = preset.packageRules[0];
  assert.deepEqual(rule.matchManagers, ['custom.regex']);
  assert.deepEqual(rule.matchDepNames, ['unbound-force/gaze']);
  assert.equal(rule.automerge, false);
  assert.equal(rule.ignoreUnstable, true);
  assert.equal(rule.separateMajorMinor, true);
  assert.equal(rule.groupName, 'Gaze releases');
  assert.notEqual(rule.groupName, config.packageRules[0].groupName);
  assert.equal(rule.allowedVersions, undefined);
});
