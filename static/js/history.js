(function initializeHistoryObservatory(global) {
  "use strict";

  const DEFAULTS = Object.freeze({
    period: "30d",
    operation: "",
    search: "",
    sort: "newest",
    page: 1,
    page_size: 8,
  });
  const VALID_PERIODS = new Set(["7d", "30d", "90d", "all"]);
  const VALID_SORTS = new Set([
    "newest",
    "oldest",
    "result_asc",
    "result_desc",
  ]);

  // Populated from GET /operations before the first report request, so an
  // operation added on the server is accepted here without a frontend edit.
  let knownOperations = new Set([""]);

  /**
   * Read filter state out of a query string, discarding anything the API
   * would reject. `allowed` defaults to the loaded catalogue and is passed
   * explicitly by the unit tests, which run without a server.
   */
  function parseQueryState(value = "", allowed = knownOperations) {
    const query = value instanceof URLSearchParams
      ? value
      : new URLSearchParams(String(value).replace(/^\?/, ""));
    const operations = allowed instanceof Set ? allowed : new Set(allowed);
    const requestedPage = Number.parseInt(query.get("page") || "1", 10);
    const period = query.get("period") || DEFAULTS.period;
    const operation = query.get("operation") || DEFAULTS.operation;
    const sort = query.get("sort") || DEFAULTS.sort;
    return {
      period: VALID_PERIODS.has(period) ? period : DEFAULTS.period,
      operation: operations.has(operation)
        ? operation
        : DEFAULTS.operation,
      search: (query.get("search") || "").slice(0, 100),
      sort: VALID_SORTS.has(sort) ? sort : DEFAULTS.sort,
      page: Number.isFinite(requestedPage) && requestedPage > 0
        ? requestedPage
        : 1,
      page_size: DEFAULTS.page_size,
    };
  }

  function buildReportQuery(state) {
    const query = new URLSearchParams({
      period: state.period,
      sort: state.sort,
      page: String(state.page),
      page_size: String(state.page_size || DEFAULTS.page_size),
    });
    if (state.operation) query.set("operation", state.operation);
    if (state.search) query.set("search", state.search.trim());
    return query.toString();
  }

  function formatNumber(value) {
    if (value === null || value === undefined) return "—";
    return new Intl.NumberFormat("en-US", {
      maximumFractionDigits: 4,
    }).format(value);
  }

  function chartBarHeight(count, maximum) {
    if (!count || !maximum) return 4;
    return Math.max(12, Math.round((count / maximum) * 100));
  }

  global.HistoryUI = {
    buildReportQuery,
    chartBarHeight,
    formatNumber,
    parseQueryState,
  };

  if (typeof document === "undefined") return;
  if (document.body?.dataset.page !== "history") return;

  let state = { ...DEFAULTS };
  let activeRequest = null;
  let searchTimer = null;
  const filterForm = document.getElementById("historyFilters");
  const reportBody = document.querySelector("[data-report-body]");
  const errorPanel = document.querySelector("[data-history-error]");
  const status = document.getElementById("historyStatus");

  function token() {
    return global.localStorage.getItem("access_token");
  }

  function clearSession() {
    const remembered = global.localStorage.getItem("remembered_identifier");
    global.localStorage.clear();
    if (remembered) {
      global.localStorage.setItem("remembered_identifier", remembered);
    }
  }

  function requireSession() {
    if (token()) return true;
    global.location.replace("/login");
    return false;
  }

  async function responseError(response) {
    const body = await response.json().catch(() => ({}));
    if (typeof body.detail === "string") return body.detail;
    return "The history report is temporarily unavailable.";
  }

  function formatDate(value, includeTime = true) {
    if (!value) return "No activity yet";
    return new Intl.DateTimeFormat("en-US", {
      dateStyle: "medium",
      ...(includeTime ? { timeStyle: "short" } : {}),
    }).format(new Date(value));
  }

  function syncControls() {
    filterForm.elements.period.value = state.period;
    filterForm.elements.operation.value = state.operation;
    filterForm.elements.search.value = state.search;
    filterForm.elements.sort.value = state.sort;
  }

  function syncUrl() {
    const query = buildReportQuery(state);
    global.history.replaceState({}, "", `${global.location.pathname}?${query}`);
  }

  function renderSummary(summary) {
    const values = {
      total: summary.total_calculations,
      operands: formatNumber(summary.average_operands),
      "operand-value": formatNumber(summary.average_operand_value),
      average: formatNumber(summary.average_result),
      highest: formatNumber(summary.highest_result),
      lowest: formatNumber(summary.lowest_result),
      favorite: summary.most_used_operation || "—",
      latest: formatDate(summary.latest_activity),
    };
    Object.entries(values).forEach(([key, value]) => {
      document.querySelectorAll(`[data-summary="${key}"]`).forEach((node) => {
        node.textContent = value;
      });
    });
    document.querySelector("[data-hero-total]").textContent =
      summary.total_calculations;
  }

  function renderOperations(operations) {
    operations.forEach((item) => {
      const card = document.querySelector(
        `[data-report-operation="${item.operation}"]`,
      );
      if (!card) return;
      card.querySelector("[data-operation-count]").textContent = item.count;
      card.querySelector("[data-operation-percent]").textContent =
        `${formatNumber(item.percentage)}%`;
      card.querySelector("[data-operation-bar]").style.width =
        `${item.percentage}%`;
    });
  }

  function renderActivity(activity) {
    const chart = document.querySelector("[data-activity-chart]");
    chart.replaceChildren();
    if (!activity.length) {
      const empty = document.createElement("p");
      empty.className = "chart-empty";
      empty.textContent = "No activity has been recorded yet.";
      chart.appendChild(empty);
      return;
    }

    const maximum = Math.max(1, ...activity.map((point) => point.count));
    activity.forEach((point, index) => {
      const bar = document.createElement("div");
      bar.className = "activity-column";
      bar.title = `${formatDate(`${point.date}T12:00:00Z`, false)}: ${point.count} calculation${point.count === 1 ? "" : "s"}`;
      const showLabel = index === 0 || index === activity.length - 1;
      bar.innerHTML = `
        <strong>${point.count || ""}</strong>
        <span style="height: ${chartBarHeight(point.count, maximum)}%"></span>
        <small>${showLabel ? formatDate(`${point.date}T12:00:00Z`, false) : ""}</small>
      `;
      chart.appendChild(bar);
    });
    chart.setAttribute(
      "aria-label",
      `Daily calculation activity. Peak: ${maximum}.`,
    );
  }

  function renderRows(report) {
    const body = document.getElementById("historyTable");
    const empty = document.querySelector("[data-history-empty]");
    const tableWrap = document.querySelector("[data-history-table-wrap]");
    const pagination = document.querySelector(".pagination");
    body.replaceChildren();

    if (!report.items.length) {
      empty.hidden = false;
      tableWrap.hidden = true;
      pagination.hidden = true;
      return;
    }

    empty.hidden = true;
    tableWrap.hidden = false;
    pagination.hidden = false;
    report.items.forEach((calculation, index) => {
      const row = document.createElement("tr");
      row.dataset.testid = "history-row";
      const itemNumber = (report.page - 1) * report.page_size + index + 1;
      row.innerHTML = `
        <td class="ledger-index">${String(itemNumber).padStart(2, "0")}</td>
        <td><span class="operation-badge">${calculation.type}</span></td>
        <td class="expression">${calculation.expression}</td>
        <td class="result-cell">${formatNumber(calculation.result)}</td>
        <td>${formatDate(calculation.created_at)}</td>
        <td><a class="ledger-open" href="/dashboard/view/${calculation.id}" aria-label="Open ${calculation.expression}">↗</a></td>
      `;
      body.appendChild(row);
    });
  }

  function renderPagination(report) {
    document.querySelector("[data-current-page]").textContent = report.page;
    document.querySelector("[data-total-pages]").textContent =
      report.total_pages;
    document.querySelector("[data-page-previous]").disabled = report.page <= 1;
    document.querySelector("[data-page-next]").disabled =
      report.page >= report.total_pages;
    document.querySelector("[data-ledger-count]").textContent =
      `${report.total_items} calculation${report.total_items === 1 ? "" : "s"} in this lens`;
  }

  function renderReport(report) {
    state.page = report.page;
    syncUrl();
    renderSummary(report.summary);
    renderOperations(report.operations);
    renderActivity(report.activity);
    renderRows(report);
    renderPagination(report);
    document.querySelector("[data-activity-caption]").textContent =
      `${report.activity.length || 0} daily observations · ${state.period === "all" ? "all time" : state.period}`;
    status.textContent = report.total_items
      ? `Report ready. Showing ${report.items.length} of ${report.total_items} matching calculations.`
      : "Report ready. No calculations match this lens.";
  }

  async function loadReport() {
    if (!requireSession()) return;
    activeRequest?.abort();
    activeRequest = new AbortController();
    reportBody.setAttribute("aria-busy", "true");
    status.textContent = "Recalculating the report…";

    try {
      const response = await fetch(
        `/reports/history?${buildReportQuery(state)}`,
        {
          headers: { Authorization: `Bearer ${token()}` },
          signal: activeRequest.signal,
        },
      );
      if (response.status === 401) {
        clearSession();
        global.location.replace("/login");
        return;
      }
      if (!response.ok) throw new Error(await responseError(response));
      const report = await response.json();
      renderReport(report);
      reportBody.hidden = false;
      errorPanel.hidden = true;
    } catch (error) {
      if (error.name === "AbortError") return;
      reportBody.hidden = true;
      errorPanel.hidden = false;
      errorPanel.querySelector("[data-history-error-message]").textContent =
        error.message;
      status.textContent = "The report could not be loaded.";
    } finally {
      reportBody.setAttribute("aria-busy", "false");
    }
  }

  function resetFilters() {
    state = { ...DEFAULTS };
    syncControls();
    syncUrl();
    loadReport();
  }

  function configureFilters() {
    syncControls();
    filterForm.addEventListener("submit", (event) => event.preventDefault());
    ["period", "operation", "sort"].forEach((name) => {
      filterForm.elements[name].addEventListener("change", (event) => {
        state[name] = event.target.value;
        state.page = 1;
        syncUrl();
        loadReport();
      });
    });
    filterForm.elements.search.addEventListener("input", (event) => {
      global.clearTimeout(searchTimer);
      searchTimer = global.setTimeout(() => {
        state.search = event.target.value.trim();
        state.page = 1;
        syncUrl();
        loadReport();
      }, 250);
    });
    document.querySelectorAll("[data-reset-filters]").forEach((button) => {
      button.addEventListener("click", resetFilters);
    });
    document.querySelector("[data-page-previous]").addEventListener(
      "click",
      () => {
        state.page = Math.max(1, state.page - 1);
        syncUrl();
        loadReport();
      },
    );
    document.querySelector("[data-page-next]").addEventListener("click", () => {
      state.page += 1;
      syncUrl();
      loadReport();
    });
    document.querySelector("[data-retry-history]").addEventListener(
      "click",
      loadReport,
    );
  }

  /** Build one distribution card per catalogue entry. */
  function renderOperationSpectrum(operations) {
    const spectrum = document.querySelector("[data-operation-spectrum]");
    if (!spectrum) return;
    spectrum.replaceChildren();
    operations.forEach((operation) => {
      const card = document.createElement("article");
      card.dataset.reportOperation = operation.name;
      card.innerHTML = `
        <div class="operation-symbol" aria-hidden="true">${operation.symbol}</div>
        <div class="operation-copy">
          <span>${operation.name}</span>
          <strong><b data-operation-count>0</b> <small>uses</small></strong>
        </div>
        <div class="spectrum-track" aria-hidden="true"><span data-operation-bar></span></div>
        <p data-operation-percent>0%</p>
      `;
      spectrum.appendChild(card);
    });
  }

  async function start() {
    const username = global.localStorage.getItem("username") || "you";
    document.querySelector("[data-history-user]").textContent = username;

    try {
      const operations = await global.CalculationUI.loadOperations();
      knownOperations = new Set([
        "",
        ...operations.map((operation) => operation.name),
      ]);
      global.CalculationUI.renderOperationOptions(
        filterForm.elements.operation,
        operations,
        { includeAll: true },
      );
      renderOperationSpectrum(operations);
    } catch (error) {
      // A missing catalogue only costs the operation lens and the
      // distribution cards. The ledger itself is still worth rendering.
      status.textContent = error.message;
    }

    state = parseQueryState(global.location.search, knownOperations);
    configureFilters();
    loadReport();
  }

  start();
})(globalThis);
