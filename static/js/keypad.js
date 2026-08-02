/**
 * Number pad entry state, with no DOM of its own.
 *
 * The API stores one operation applied to a list of operands, so this keeps
 * the same shape: a committed `operands` list plus the digits currently being
 * typed. Pressing an operator folds the pending digits into the list, which is
 * how `12 + 4 + 3` becomes {type: "addition", inputs: [12, 4, 3]}.
 *
 * Arity comes from the catalogue rather than being assumed, so a unary
 * operation such as square root is bounded to a single operand automatically.
 */
(function initializeKeypadState(global) {
  "use strict";

  const DIGITS = new Set(["0", "1", "2", "3", "4", "5", "6", "7", "8", "9"]);
  const FALLBACK = Object.freeze({
    symbol: "?",
    minimum_operands: 2,
    maximum_operands: 20,
    notation: "infix",
  });

  /** Render a committed operand back into editable digits. */
  function formatOperand(value) {
    return String(value);
  }

  function createKeypad(options = {}) {
    const describe = options.describe || (() => null);
    let operation = options.operation || "addition";
    let operands = [];
    let entry = "";

    function info() {
      return describe(operation) || FALLBACK;
    }

    /** The typed digits as a number, or null while they are unusable. */
    function entryValue() {
      if (!/\d/.test(entry)) return null;
      const value = Number(entry);
      return Number.isFinite(value) ? value : null;
    }

    function pendingOperands() {
      const value = entryValue();
      return value === null ? [...operands] : [...operands, value];
    }

    function expression() {
      const parts = operands.map(formatOperand);
      if (entry) parts.push(entry);
      if (!parts.length) return "0";
      if (info().notation === "prefix") {
        return `${info().symbol}${parts[parts.length - 1]}`;
      }
      return parts.join(` ${info().symbol} `);
    }

    function ready() {
      const count = pendingOperands().length;
      return (
        count >= info().minimum_operands && count <= info().maximum_operands
      );
    }

    function snapshot() {
      return {
        operation,
        operands: [...operands],
        entry,
        expression: expression(),
        inputs: pendingOperands(),
        ready: ready(),
      };
    }

    function atCapacity() {
      return operands.length >= info().maximum_operands;
    }

    function digit(value) {
      const character = String(value);
      if (!DIGITS.has(character)) return snapshot();
      // Refuse a new operand once the operation is full rather than building
      // an expression the server is guaranteed to reject.
      if (!entry && atCapacity()) return snapshot();
      if (entry === "0") entry = "";
      else if (entry === "-0") entry = "-";
      entry += character;
      return snapshot();
    }

    function decimal() {
      if (entry.includes(".")) return snapshot();
      if (!entry && atCapacity()) return snapshot();
      entry = entry === "" || entry === "-" ? `${entry}0.` : `${entry}.`;
      return snapshot();
    }

    function negate() {
      entry = entry.startsWith("-") ? entry.slice(1) : `-${entry}`;
      return snapshot();
    }

    /** Delete a digit, then reopen the previous operand for editing. */
    function backspace() {
      if (entry) entry = entry.slice(0, -1);
      else if (operands.length) entry = formatOperand(operands.pop());
      return snapshot();
    }

    function clearEntry() {
      entry = "";
      return snapshot();
    }

    function clearAll() {
      operands = [];
      entry = "";
      return snapshot();
    }

    function commit() {
      const value = entryValue();
      if (value === null || atCapacity()) return false;
      operands.push(value);
      entry = "";
      return true;
    }

    function chooseOperation(name) {
      commit();
      operation = name;
      // Switching to a narrower operation keeps the freshest operands.
      const limit = info().maximum_operands;
      if (operands.length > limit) operands = operands.slice(-limit);
      return snapshot();
    }

    function payload() {
      return { type: operation, inputs: pendingOperands() };
    }

    return {
      backspace,
      chooseOperation,
      clearAll,
      clearEntry,
      commit,
      decimal,
      digit,
      negate,
      payload,
      snapshot,
    };
  }

  global.KeypadUI = { createKeypad };
})(globalThis);
