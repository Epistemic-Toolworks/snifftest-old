// Questions whose answers are not the same pair on every question, and "Rejected" as an answer.
"use strict";
const test = require("node:test"), assert = require("node:assert");
const L = require("./helpers.js"), Checks = require("../../app/checks.js");
const N = 150;
/* One poll per index, one row per answer: contests is [[contest, [[answer, f(i)], ...]], ...] */
const file = (contests) => ({bytes: Buffer.from(L.specCsv([].concat(...Array.from({length: N}, (_, i) => [].concat(...contests.map(([contest, answers]) =>
  answers.map(([answer, f]) => ({poll: "P" + i, contest, answer, votes: f(i)}))))))), "utf8"), name: "x.csv"});

test("an Approved or Rejected measure keeps both answers (Rejected is not spoiled ballots there)", () => {
  const o = L.load(file([["Q1", [["Approved", (i) => 40 + (i % 17)], ["Rejected", (i) => 60 - (i % 13)]]]]));
  assert.deepEqual(o.rd.contests.map((c) => c.options), [["Approved", "Rejected"]]);
  assert.equal(Checks.ballotKind(o.rd), "questions");
});

test("spoiled ballots are the rejected column, not an answer: Yes and No stay the only two answers", () => {
  const rows = [].concat(...Array.from({length: N}, (_, i) => [["Yes", 40 + (i % 17)], ["No", 60 - (i % 13)]].map(([answer, votes]) => ({poll: "P" + i, contest: "Q1", answer, votes, rejected: i % 3}))));
  const o = L.load({bytes: Buffer.from(L.specCsv(rows), "utf8"), name: "x.csv"});
  assert.deepEqual(o.rd.contests.map((c) => c.options), [["Yes", "No"]]);
});

test("questions with different pairs of answers the page knows are read as a referendum, and checked", () => {
  const a = (i) => 30 + (i % 41);
  const o = L.load(file([["Q1", [["Approved", a], ["Rejected", (i) => 100 - a(i)]]], ["Q2", [["Yes", (i) => a(i) + 3], ["No", (i) => 97 - a(i)]]],
    ["Q3", [["Repealed", (i) => 100 - a(i)], ["Maintained", a]]], ["Q4", [["Option 1", (i) => a(i) - 2], ["Option 2", (i) => 102 - a(i)]]]]));
  assert.equal(o.rd.labels, null);
  assert.equal(Checks.ballotKind(o.rd), "questions");
  assert.ok(o.T && o.T.Q === 4, "all four questions are in the check");
});

test("two-name contests with names the page does not know are still candidate races", () => {
  const o = L.load(file([["R1", [["Smith", (i) => 40 + (i % 9)], ["Jones", (i) => 50 - (i % 7)]]], ["R2", [["Brown", (i) => 30 + (i % 5)], ["Green", (i) => 45 - (i % 3)]]]]));
  assert.equal(Checks.ballotKind(o.rd), "races");
});
