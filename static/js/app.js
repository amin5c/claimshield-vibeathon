(function () {
  "use strict";

  var PRESETS = {
    safe: {
      member_id: "M-1001",
      amount: "185.00",
      diagnosis: "Annual wellness visit",
      treatment: "Office visit"
    },
    mri: {
      member_id: "M-2044",
      amount: "24800.00",
      diagnosis: "Headache evaluation",
      treatment: "MRI brain"
    },
    fracture: {
      member_id: "M-2045",
      amount: "10000.00",
      diagnosis: "Limb fracture",
      treatment: "Fracture treatment"
    },
    duplicate: {
      member_id: "M-2044",
      amount: "24800.00",
      diagnosis: "Headache evaluation",
      treatment: "MRI brain"
    }
  };

  var BASELINES = [
    ["office visit", 450], ["fracture", 3200], ["mri", 4800], ["x-ray", 950],
    ["physical therapy", 350], ["colonoscopy", 5500], ["checkup", 400],
    ["emergency", 7000], ["surgery", 55000], ["lab", 650]
  ];

  function todayISO() {
    return new Date().toISOString().slice(0, 10);
  }

  function estimateRisk(amount, diagnosis, treatment) {
    var text = ((diagnosis || "") + " " + (treatment || "")).toLowerCase();
    var baseline = null;
    var key = null;
    BASELINES.forEach(function (pair) {
      if (text.indexOf(pair[0]) !== -1 && (baseline === null || pair[1] < baseline)) {
        baseline = pair[1];
        key = pair[0];
      }
    });
    if (!baseline) {
      if (/visit|consult|checkup|exam|routine/.test(text)) baseline = 650;
      else if (amount >= 8000) return { score: 55, hint: "High amount with no clear procedure match." };
      else return { score: Math.min(35, Math.round(amount / 300)), hint: "Enter more details for a sharper preview." };
    }
    var ratio = amount / baseline;
    var score = 0;
    var hint = "Looks typical for " + key + ".";
    if (ratio > 3) { score = 88; hint = "Extreme vs typical " + key + " pricing (~" + ratio.toFixed(1) + "x)."; }
    else if (ratio > 2.2) { score = 65; hint = "Well above typical " + key + " cost (" + ratio.toFixed(1) + "x)."; }
    else if (ratio > 1.6) { score = 48; hint = "Above typical " + key + " range."; }
    else if (ratio > 1.25) { score = 32; hint = "Slightly elevated for " + key + "."; }
    else { score = Math.min(20, Math.round(ratio * 12)); }
    if (amount >= 12000) score = Math.max(score, 60);
    return { score: Math.min(100, score), hint: hint };
  }

  function riskLabel(score) {
    var safe = 40, high = 70;
    var html = document.documentElement;
    var s = html.getAttribute("data-safe-threshold");
    var h = html.getAttribute("data-high-threshold");
    if (s) safe = parseInt(s, 10);
    if (h) high = parseInt(h, 10);
    if (score < safe) return "Safe";
    if (score < high) return "Suspicious";
    return "High Risk";
  }

  function initPresets() {
    document.querySelectorAll(".preset-chip").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var key = btn.getAttribute("data-preset");
        var data = PRESETS[key];
        if (!data) return;
        Object.keys(data).forEach(function (field) {
          var el = document.getElementById(field);
          if (el) el.value = data[field];
        });
        var dateEl = document.getElementById("service_date");
        if (dateEl && !dateEl.value) dateEl.value = todayISO();
        updateLivePreview();
        btn.classList.add("preset-active");
        setTimeout(function () { btn.classList.remove("preset-active"); }, 400);
      });
    });
  }

  function updateLivePreview() {
    var panel = document.getElementById("livePreview");
    if (!panel || panel.classList.contains("hidden")) return;
    var amount = parseFloat((document.getElementById("amount") || {}).value || "0");
    var diagnosis = (document.getElementById("diagnosis") || {}).value || "";
    var treatment = (document.getElementById("treatment") || {}).value || "";
    var scoreEl = document.getElementById("liveScore");
    var hintEl = document.getElementById("liveHint");
    var fill = document.getElementById("liveMeterFill");
    if (!amount || (!diagnosis && !treatment)) {
      if (scoreEl) scoreEl.textContent = "—";
      if (hintEl) hintEl.textContent = "Start typing to see an estimated risk band.";
      if (fill) fill.style.width = "0%";
      return;
    }
    var est = estimateRisk(amount, diagnosis, treatment);
    var label = riskLabel(est.score);
    if (scoreEl) scoreEl.textContent = est.score + " · " + label;
    if (hintEl) hintEl.textContent = est.hint;
    if (fill) {
      fill.style.width = est.score + "%";
      fill.className = "live-meter-fill band-" + label.toLowerCase().replace(" ", "-");
    }
  }

  function initLivePreview() {
    ["amount", "diagnosis", "treatment"].forEach(function (id) {
      var el = document.getElementById(id);
      if (el) el.addEventListener("input", updateLivePreview);
    });
    updateLivePreview();
  }

  function initDashboardFilters() {
    var bar = document.querySelector(".filter-bar");
    var table = document.getElementById("claimsTable");
    if (!bar || !table) return;
    var rows = table.querySelectorAll("tbody tr");
    var countEl = document.getElementById("visibleCount");

    function applyFilter(filter) {
      var visible = 0;
      rows.forEach(function (row) {
        var risk = row.getAttribute("data-risk") || "";
        var show = filter === "all"
          || (filter === "flagged" && (risk === "suspicious" || risk === "high-risk"))
          || risk === filter
          || (filter === "high" && risk === "high-risk");
        row.style.display = show ? "" : "none";
        if (show) visible++;
      });
      if (countEl) countEl.textContent = visible;
      bar.querySelectorAll(".filter-chip").forEach(function (chip) {
        chip.classList.toggle("active", chip.getAttribute("data-filter") === filter);
      });
    }

    bar.querySelectorAll(".filter-chip").forEach(function (chip) {
      chip.addEventListener("click", function () {
        applyFilter(chip.getAttribute("data-filter"));
      });
    });

    var def = bar.getAttribute("data-default-filter") || "all";
    applyFilter(def);
  }

  function initRangeOutputs() {
    document.querySelectorAll("input[type=range][data-range-out]").forEach(function (range) {
      var out = document.getElementById(range.getAttribute("data-range-out"));
      function sync() { if (out) out.textContent = range.value; }
      range.addEventListener("input", sync);
      sync();
    });
  }

  function initThemePreview() {
    document.querySelectorAll(".chip-option input").forEach(function (input) {
      input.addEventListener("change", function () {
        var html = document.documentElement;
        if (input.name === "theme") html.setAttribute("data-theme", input.value);
        if (input.name === "accent") html.setAttribute("data-accent", input.value);
      });
    });
  }

  function initDefaultDate() {
    var dateEl = document.getElementById("service_date");
    if (dateEl && !dateEl.value) dateEl.value = todayISO();
  }

  document.addEventListener("DOMContentLoaded", function () {
    initPresets();
    initLivePreview();
    initDashboardFilters();
    initRangeOutputs();
    initThemePreview();
    initDefaultDate();
  });
})();
