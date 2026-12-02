<script setup>
// Number fields are plain text boxes that keep only digits: a type="number"
// box changes its value when the page is scrolled over it, and its arrows
// are easy to hit by accident. Works on an <input> or a Vuetify field.
const vDigits = {
  mounted(el) {
    const input = el.tagName === "INPUT" ? el : el.querySelector("input")
    if (!input) return
    input.setAttribute("inputmode", "numeric")
    input.addEventListener("input", () => {
      const clean = input.value.replace(/\D/g, "")
      if (clean !== input.value) {
        input.value = clean
        input.dispatchEvent(new Event("input"))
      }
    })
  },
}

import { ref, onMounted, onUnmounted, computed, watch } from "vue";
import { useRoute } from "vue-router";
import { useTurnstile } from "~/composables/useTurnstile";

// communication
const { $backend } = useNuxtApp()
const route = useRoute()

// State
const queryLang = route.query.locale || route.query.lang;
const lang = ref(["en", "nl", "fr"].includes(queryLang) ? queryLang : "en");
const waitingdialog = ref(false);
const submitCooldown = ref(false);
const errorText = ref("");
const submitted = ref(false);
// Addresses the backend could not send the registration copy to.
const confirmationFailed = ref("");
// Cloudflare Turnstile: the backend gives a site key only while it checks the
// token. Without one there is no widget and nothing to wait for.
const turnstileSitekey = ref("");
const turnstileEl = ref(null);
const { token: turnstileToken, reset: resetTurnstile } = useTurnstile({
  sitekey: turnstileSitekey,
  element: turnstileEl,
  language: lang,
  action: "fide_registration",
});
const turnstilePending = computed(() => !!turnstileSitekey.value && !turnstileToken.value);

// Lookups and Translations
const lookups = ref({
  yes_no: [],
  age_limit_options: [],
  inc_delay_options: [],
  tiebreak_options: [],
  software_options: [],
  tournament_report_options: [],
  kind_of_arbiters_options: [],
  tournament_system_options: [],
  fide_people: {},
  fide_names: [],
  time_control_types: [],
  time_control_desc: {}
});
const translations = ref(null);

// Form data
const form = ref({
  invoice_email: "",
  invoice_clubnr: "",
  fide_laws_followed: "Yes",
  national_championship_143a: "No",
  on_fide_calendar: "No",
  tournament_report: "",
  tournament_type: "Over the Board",
  event_name: "",
  city: "",
  country: "BEL",
  expected_players: "",
  tournament_system: "",
  rounds_reported: "",
  multiple_round_days: "0",
  report_per_round: false,
  // Ticked: the organiser knows a report is due by 10:00 on day x-1 (see
  // getReportDeadline); the server asks for it for the same reports.
  report_deadline_ack: false,
  female_only: "No",
  start_date: "",
  end_date: "",
  title_norms: "No",
  gm_wgm_norms: "No",
  chief_arbiter_name: "", chief_arbiter_fide_id: "",
  dep_chief_arbiter1_name: "", dep_chief_arbiter1_fide_id: "",
  dep_chief_arbiter2_name: "", dep_chief_arbiter2_fide_id: "",
  kind_of_arbiters: "",
  arbiter1_name: "", arbiter1_fide_id: "",
  arbiter2_name: "", arbiter2_fide_id: "",
  arbiter3_name: "", arbiter3_fide_id: "",
  arbiter4_name: "", arbiter4_fide_id: "",
  chief_organizer_name: "", chief_organizer_fide_id: "",
  organizer1_name: "", organizer1_fide_id: "",
  organizer2_name: "", organizer2_fide_id: "",
  organizer3_name: "", organizer3_fide_id: "",
  time_control_code: "", time_control_desc: "", timectl_other_desc: "",
  timectl1_moves: "", timectl1_minutes: "", timectl1_inc_type: "", timectl1_inc_seconds: "",
  timectl2_moves: "", timectl2_minutes: "", timectl2_inc_type: "", timectl2_inc_seconds: "",
  timectl_final_minutes: "", timectl_final_inc_type: "", timectl_final_inc_seconds: "",
  max_rating: "",
  age_limit: "", age_limit_value: "",
  all_digital_clocks: "Yes",
  internet_tx: "No", internet_tx_boards: "",
  tiebreak_method: "", tiebreak_other: "",
  software: "", software_other: "", software_version: "",
  pgn_provided: "No",
  contact_email: "", homepage: "", prize_fund: "", remarks: "",
  communication_language: ["nl", "fr"].includes(queryLang) ? queryLang : "en"
});

// Create round fields
for (let i = 1; i <= 40; i++) {
  form.value[`round${i}_date`] = "";
  form.value[`round${i}_end_date`] = "";
  form.value[`round${i}_report`] = "";
}

// Translations helpers
const tUI = (key) => translations.value?.[lang.value]?.ui?.[key] || key;
const tField = (key) => translations.value?.[lang.value]?.fields?.[key] || key;
const tCat = (key) => translations.value?.[lang.value]?.categories?.[key] || key;
const tMsg = (key) => translations.value?.[lang.value]?.messages?.[key] || key;

const tOptYesNo = (val) => translations.value?.[lang.value]?.options?.yes_no?.[val] || val;
const tOptAge = (val) => translations.value?.[lang.value]?.options?.age_limit?.[val] || val;
const tOptInc = (val) => translations.value?.[lang.value]?.options?.inc_delay?.[val] || val;

// Computed Properties
const isLongTournament = computed(() => form.value.tournament_report === 'New long tournament');
const roundsCount = computed(() => parseInt(form.value.rounds_reported) || 0);

const eventNameHasIllegalChars = computed(() =>
  form.value.event_name ? /[^A-Za-z0-9 -]/.test(form.value.event_name) : false
);

const timeControlDescOptions = computed(() => {
  if (!form.value.time_control_code) return [];
  return lookups.value.time_control_desc[form.value.time_control_code] || [];
});

const totalMinutes = computed(() => {
  if (form.value.time_control_code !== 'Standard') return 0;
  
  if (form.value.time_control_desc === 'Other') {
    const m1 = parseInt(form.value.timectl1_minutes, 10) || 0;
    const m2 = parseInt(form.value.timectl2_minutes, 10) || 0;
    const m3 = parseInt(form.value.timectl_final_minutes, 10) || 0;
    // The increment runs the whole game; the final session always has it.
    const inc = parseInt(form.value.timectl_final_inc_seconds || form.value.timectl1_inc_seconds, 10) || 0;
    return m1 + m2 + m3 + inc;
  }
  
  const desc = form.value.time_control_desc;
  if (!desc) return 0;
  
  let totalMins = 0;
  const minMatches = desc.matchAll(/(\d+)min/g);
  for (const m of minMatches) {
    totalMins += parseInt(m[1], 10);
  }
  
  let incMins = 0;
  const incMatch = desc.match(/(\d+)sec\/move(?: from move (\d+))?/);
  if (incMatch) {
    const sec = parseInt(incMatch[1], 10);
    const startMove = incMatch[2] ? parseInt(incMatch[2], 10) : 1;
    if (startMove === 1) {
      incMins = sec;
    } else if (startMove < 60) {
      incMins = (sec * (60 - startMove)) / 60;
    }
  }
  
  return totalMins + incMins;
});

const ratingRequirement = computed(() => {
  if (form.value.time_control_code !== 'Standard') return 'ok';
  const mins = totalMinutes.value;
  if (mins <= 0) return 'ok';
  
  if (mins < 60) {
    return 'not_rateable';
  } else if (mins < 90) {
    const val = parseInt(form.value.max_rating, 10);
    return (!isNaN(val) && val < 1800) ? 'ok' : 'require_1800';
  } else if (mins < 120) {
    const val = parseInt(form.value.max_rating, 10);
    return (!isNaN(val) && val < 2400) ? 'ok' : 'require_2400';
  }
  return 'ok';
});

const isLateRegistration = computed(() => {
  if (!form.value.start_date) return false;
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const parts = form.value.start_date.split('-');
  if (parts.length !== 3) return false;
  const start = new Date(parseInt(parts[0], 10), parseInt(parts[1], 10) - 1, parseInt(parts[2], 10));
  if (isNaN(start.getTime())) return false;
  const diffMs = start.getTime() - today.getTime();
  const diffDays = Math.ceil(diffMs / (1000 * 60 * 60 * 24));
  return diffDays < 14;
});

// Helper functions for round dates and FIDE period logic
// FIDE periods:
//   - Days 1 to (lastDay-2): regular month period → key "YYYY-MM"
//   - Last 2 days (lastDay-1, lastDay): transition period → key "YYYY-MM-late"
// These are 3 DISTINCT periods across a month boundary.
function getFidePeriod(dateString) {
  if (!dateString) return null;
  const parts = dateString.split('-');
  if (parts.length !== 3) return null;
  const year = parseInt(parts[0], 10);
  const month = parseInt(parts[1], 10);
  const day = parseInt(parts[2], 10);
  if (isNaN(year) || isNaN(month) || isNaN(day)) return null;

  const lastDay = new Date(year, month, 0).getDate();

  if (day >= lastDay - 1) {
    // Last 2 days of month: own distinct period, stays in this month but marked 'late'
    return {
      year,
      month,
      late: true,
      key: `${year}-${String(month).padStart(2, '0')}-late`
    };
  }

  return {
    year,
    month,
    late: false,
    key: `${year}-${String(month).padStart(2, '0')}`
  };
}

// How many days a tournament lasts, both ends counted: the 1st to the 30th is
// 30 days. Same as single_report_days in api_fide.py.
function singleReportDays(start, end) {
  const a = Date.parse(`${start}T00:00:00Z`);
  const b = Date.parse(`${end}T00:00:00Z`);
  if (isNaN(a) || isNaN(b)) return null;
  return Math.round((b - a) / 86400000) + 1;
}

// FIDE Rating Regulations 4.1: a tournament lasting more than 30 days reports
// its results every month, so it cannot be "All rounds in 1 report". That is
// FIDE's only limit: crossing a month's end, or two rating lists, is still
// one tournament, rated on the list its last day falls under.
const MAX_SINGLE_REPORT_DAYS = 30;

const isSingleReportTooLong = computed(() => {
  if (form.value.tournament_report !== 'All rounds in 1 report') return false;
  if (!form.value.start_date || !form.value.end_date) return false;
  const days = singleReportDays(form.value.start_date, form.value.end_date);
  return days !== null && days > MAX_SINGLE_REPORT_DAYS;
});

function getRoundDateError(index) {
  if (index <= 1) return "";
  const currentDate = form.value[`round${index}_date`];
  if (!currentDate) return "";
  
  // Find the previous populated date
  let prevDate = "";
  let prevIdx = 0;
  for (let i = index - 1; i >= 1; i--) {
    if (form.value[`round${i}_date`]) {
      prevDate = form.value[`round${i}_date`];
      prevIdx = i;
      break;
    }
  }
  
  if (prevDate && currentDate < prevDate) {
    return tMsg('round_dates_order_error')
      .replace('{num}', index)
      .replace('{prev_num}', prevIdx);
  }
  return "";
}

// The optional end date of a round: empty means a one day round.
// A round with an end date is one round played over two dates (a weekend,
// or a week apart), not the window in which it may be played. Workbooks with
// 20 to 55 day "rounds" spanning month ends reached FIDE registration in
// 2026-09, so the form now refuses them:
//   - at most a week apart (crossing into the next FIDE rating period is
//     allowed, with a warning: getRoundEndDateWarning),
//   - ending before the next round starts.
const ROUND_MAX_DAYS = 7;

function daysBetween(a, b) {
  return Math.round((Date.parse(b + 'T00:00:00Z') - Date.parse(a + 'T00:00:00Z')) / 86400000);
}

function getRoundEndDateError(index) {
  const startDate = form.value[`round${index}_date`];
  const endDate = form.value[`round${index}_end_date`];
  if (!startDate || !endDate) return "";
  if (endDate < startDate) {
    return tMsg('round_end_date_order_error').replace(/\{num\}/g, index);
  }
  const fill = (key, extra = {}) => {
    let msg = tMsg(key)
      .replace(/\{num\}/g, index)
      .replace(/\{start\}/g, startDate)
      .replace(/\{end\}/g, endDate);
    for (const [k, v] of Object.entries(extra)) msg = msg.replace(new RegExp(`\\{${k}\\}`, 'g'), v);
    return msg;
  };
  const days = daysBetween(startDate, endDate);
  if (days > ROUND_MAX_DAYS) {
    return fill('round_end_date_too_long', { days });
  }
  const nextStart = form.value[`round${index + 1}_date`];
  if (index < roundsCount.value && nextStart && endDate > nextStart) {
    return fill('round_end_date_overlap_error', { next: index + 1, next_start: nextStart });
  }
  return "";
}

// A round that starts in one FIDE rating period and ends in the next is
// allowed (a week of club-night matches over a month end), but worth a look.
// Never blocks the form.
function getRoundEndDateWarning(index) {
  const startDate = form.value[`round${index}_date`];
  const endDate = form.value[`round${index}_end_date`];
  if (!startDate || !endDate || getRoundEndDateError(index)) return "";
  const p1 = getFidePeriod(startDate);
  const p2 = getFidePeriod(endDate);
  if (!p1 || !p2 || p1.key === p2.key) return "";
  return tMsg('round_end_date_crosses_period_warning')
    .replace(/\{num\}/g, index)
    .replace(/\{start\}/g, startDate)
    .replace(/\{end\}/g, endDate);
}

// KBSB rule: the report reaches the KBSB within 4 days after its end date
// (for a New long tournament, the end of the report's last round: its end
// date, else its date). Day x-1 at 10:00, x the last day of the month, is the
// last chance for that month's FIDE list. An end date from x-6 to x-2 is the
// critical window: 4 days would be too late, so the form warns and asks for a
// tick. The last two days of a month are FIDE's transition period
// (getFidePeriod above): not critical, and the report counts for the next
// month's list, so its last chance is day x-1 of the next month. Mirrors
// get_report_deadline in api_fide.py.
const REPORT_DAYS = 4;

function getReportDeadline(dateString) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(dateString || '');
  if (!m) return null;
  const year = parseInt(m[1], 10);
  const month = parseInt(m[2], 10);
  const day = parseInt(m[3], 10);
  if (month < 1 || month > 12) return null;
  const lastDay = new Date(Date.UTC(year, month, 0)).getUTCDate();
  if (day < 1 || day > lastDay) return null;
  const iso = (d) => d.toISOString().slice(0, 10);
  const critical = day >= lastDay - 6 && day <= lastDay - 2;
  // Day -1 of the month after next: the day before the next month's last day.
  const lastChance = day >= lastDay - 1
    ? iso(new Date(Date.UTC(year, month + 1, -1)))
    : iso(new Date(Date.UTC(year, month - 1, lastDay - 1)));
  return {
    expected: iso(new Date(Date.UTC(year, month - 1, day + REPORT_DAYS))),
    lastChance,
    critical,
    cutoff: critical ? lastChance : null,
  };
}

// "5 oktober 2026" / "5 octobre 2026" / "5 October 2026", in the form's language.
const DATE_LOCALES = { nl: 'nl-BE', fr: 'fr-BE', en: 'en-GB' };

function formatFormDate(isoDate, language, withYear = true) {
  const [y, mo, d] = isoDate.split('-').map(Number);
  const options = { day: 'numeric', month: 'long', timeZone: 'UTC' };
  if (withYear) options.year = 'numeric';
  return new Intl.DateTimeFormat(DATE_LOCALES[language] || 'en-GB', options)
    .format(new Date(Date.UTC(y, mo - 1, d)));
}

// "A, B en C" / "A, B et C" / "A, B and C".
function formatList(texts, language) {
  return new Intl.ListFormat(DATE_LOCALES[language] || 'en-GB', { type: 'conjunction' }).format(texts);
}

// Fills {deadline} (day and month), {month} and {of_month} (French: de/d').
function fillCutoff(template, cutoff, language) {
  const [y, mo] = cutoff.split('-').map(Number);
  const month = new Intl.DateTimeFormat(DATE_LOCALES[language] || 'en-GB', { month: 'long', timeZone: 'UTC' })
    .format(new Date(Date.UTC(y, mo - 1, 1)));
  const ofMonth = /^[aeiou]/.test(month) ? `d'${month}` : `de ${month}`;
  return template
    .replace(/\{deadline\}/g, formatFormDate(cutoff, language, false))
    .replace(/\{month\}/g, month)
    .replace(/\{of_month\}/g, ofMonth);
}

// "ronde 5" / "rondes 7, 8 en 9", in the form's language.
function formatRounds(rounds) {
  const key = rounds.length === 1 ? 'report_rounds_one' : 'report_rounds_many';
  return tMsg(key).replace('{rounds}', formatList(rounds.map(String), lang.value));
}

// Fills {num}, {rounds} and {date} (the expected date) for a report.
function fillReport(template, report) {
  let text = template.replace(/\{date\}/g, formatFormDate(report.deadline.expected, lang.value));
  if (report.num !== null) {
    text = text.replace(/\{num\}/g, report.num).replace(/\{rounds\}/g, formatRounds(report.rounds));
  }
  return text;
}

// A round's end: its optional end date, else its date.
const roundEnd = (i) => form.value[`round${i}_end_date`] || form.value[`round${i}_date`];

// The reports, each with its deadline. A New long tournament has one report
// per report number (recalculateReportNumbers below), a file covering its
// rounds, and the end of its last round decides the deadline. Any other
// tournament is one report ending on the end date (num and rounds null).
const reports = computed(() => {
  if (!isLongTournament.value) {
    const deadline = getReportDeadline(form.value.end_date);
    return deadline ? [{ num: null, rounds: null, lastRound: null, deadline }] : [];
  }
  const groups = new Map();
  for (let i = 1; i <= roundsCount.value; i++) {
    const num = parseInt(form.value[`round${i}_report`], 10);
    if (!num) continue;
    const group = groups.get(num) || { num, rounds: [], end: '' };
    group.rounds.push(i);
    if (roundEnd(i) > group.end) group.end = roundEnd(i);
    groups.set(num, group);
  }
  return [...groups.values()]
    .sort((a, b) => a.num - b.num)
    .map(g => ({ num: g.num, rounds: g.rounds, lastRound: Math.max(...g.rounds), deadline: getReportDeadline(g.end) }))
    .filter(r => r.deadline);
});

// The lines for a report: when it is expected and the last chance for its
// rating list or, in the critical window, only the warning: "4 days after the
// end" would name a date past the cutoff.
function reportLines(report) {
  const kind = report.num === null ? 'tournament' : 'report';
  const deadline = report.deadline;
  return {
    expected: deadline.critical
      ? ''
      : `${fillReport(tMsg(`report_expected_${kind}`), report)} ${fillCutoff(tMsg('report_last_chance'), deadline.lastChance, lang.value)}`,
    warning: deadline.critical
      ? fillCutoff(fillReport(tMsg(`report_deadline_critical_${kind}`), report), deadline.cutoff, lang.value)
      : '',
  };
}

// A long tournament shows each report's lines under its last round.
const reportLinesByLastRound = computed(() =>
  Object.fromEntries(reports.value.filter(r => r.num !== null).map(r => [r.lastRound, reportLines(r)]))
);

const tournamentReportLines = computed(() =>
  !isLongTournament.value && reports.value.length ? reportLines(reports.value[0]) : null
);

// The reports whose last round ends in the critical window.
const criticalReports = computed(() => reports.value.filter(r => r.deadline.critical));

// "rapport 3 (rondes 7, 8 en 9) uiterlijk op 29 juni 2027 om 10u", for the
// checkbox and its error.
const criticalReportsText = computed(() =>
  formatList(criticalReports.value.map(r => fillReport(
    tMsg(r.num === null ? 'report_ack_item_tournament' : 'report_ack_item_report')
      .replace(/\{cutoff\}/g, formatFormDate(r.deadline.cutoff, lang.value)),
    r,
  )), lang.value)
);

// A tick counts for the reports it was given for: new reports, new tick.
watch(() => criticalReports.value.map(r => `${r.num}:${r.rounds}:${r.deadline.cutoff}`).join(','), () => {
  form.value.report_deadline_ack = false;
});

function recalculateReportNumbers() {
  if (!isLongTournament.value) return;

  const count = roundsCount.value;
  const roundsData = [];

  for (let i = 1; i <= count; i++) {
    const dateVal = form.value[`round${i}_date`];
    if (dateVal) {
      const period = getFidePeriod(dateVal);
      roundsData.push({
        index: i,
        dateVal: dateVal,
        period: period
      });
    }
  }

  // Get unique FIDE periods
  const uniquePeriods = [];
  roundsData.forEach(item => {
    if (item.period) {
      const exists = uniquePeriods.some(p => p.key === item.period.key);
      if (!exists) {
        uniquePeriods.push(item.period);
      }
    }
  });

  // Sort periods chronologically: regular month < late month < next regular month
  uniquePeriods.sort((a, b) => {
    if (a.year !== b.year) return a.year - b.year;
    if (a.month !== b.month) return a.month - b.month;
    return (a.late ? 1 : 0) - (b.late ? 1 : 0);
  });

  // Assign report numbers
  // Some leagues have pairing software that writes one report per round, and
  // those reports cannot be merged: then the rounds are simply numbered
  // 1, 2, 3, ... instead of grouped per FIDE rating period.
  const perRound = form.value.report_per_round === true;
  for (let i = 1; i <= 40; i++) {
    if (i <= count) {
      const dateVal = form.value[`round${i}_date`];
      if (dateVal) {
        if (perRound) {
          form.value[`round${i}_report`] = String(i);
        } else {
          const item = roundsData.find(r => r.index === i);
          if (item && item.period) {
            const idx = uniquePeriods.findIndex(p => p.key === item.period.key);
            form.value[`round${i}_report`] = String(idx + 1);
          } else {
            form.value[`round${i}_report`] = "";
          }
        }
      } else {
        form.value[`round${i}_report`] = "";
      }
    } else {
      form.value[`round${i}_report`] = "";
    }
  }

  // Recalculate start and end dates, a round end date counts as a played date
  const activeDates = roundsData
    .flatMap(r => [r.dateVal, form.value[`round${r.index}_end_date`]])
    .filter(Boolean)
    .sort();
  if (activeDates.length > 0) {
    form.value.start_date = activeDates[0];
    form.value.end_date = activeDates[activeDates.length - 1];
  } else {
    form.value.start_date = "";
    form.value.end_date = "";
  }
}

// Whether the custom time control has a first period with a number of moves
// before the rest of the game. Not a form field of its own: it follows from
// the first control's moves and minutes, so a form loaded back shows the
// right shape.
const tcSecondPeriod = ref(false);

watch(
  () => [form.value.timectl1_moves, form.value.timectl1_minutes],
  ([moves, minutes]) => {
    if (moves || minutes) tcSecondPeriod.value = true;
  },
  { immediate: true }
);

watch(tcSecondPeriod, (on) => {
  if (on) return;
  form.value.timectl1_moves = "";
  form.value.timectl1_minutes = "";
});

// FIDE's own description style, e.g. "90min/40moves+30min/end+30sec/move
// from move 1". The increment is asked once and runs the whole game, so with
// a first period it goes on the first control as well as the final session.
watch(
  () => [
    form.value.time_control_desc, tcSecondPeriod.value, form.value.timectl1_minutes,
    form.value.timectl1_moves, form.value.timectl_final_minutes,
    form.value.timectl_final_inc_seconds, form.value.timectl_final_inc_type
  ],
  () => {
    const f = form.value;
    if (f.time_control_desc !== 'Other') return;
    f.timectl2_moves = "";
    f.timectl2_minutes = "";
    f.timectl2_inc_type = "";
    f.timectl2_inc_seconds = "";
    f.timectl1_inc_type = tcSecondPeriod.value ? f.timectl_final_inc_type : "";
    f.timectl1_inc_seconds = tcSecondPeriod.value ? f.timectl_final_inc_seconds : "";
    if (!f.timectl_final_minutes || (tcSecondPeriod.value && (!f.timectl1_moves || !f.timectl1_minutes))) {
      f.timectl_other_desc = "";
      return;
    }
    let desc = tcSecondPeriod.value
      ? `${f.timectl1_minutes}min/${f.timectl1_moves}moves+${f.timectl_final_minutes}min/end`
      : `${f.timectl_final_minutes}min/end`;
    const sec = parseInt(f.timectl_final_inc_seconds, 10) || 0;
    if (sec > 0) {
      desc += f.timectl_final_inc_type === 'Delay'
        ? `+${sec}sec DELAY /move from move 1`
        : `+${sec}sec/move from move 1`;
    }
    f.timectl_other_desc = desc;
  }
);

watch(() => form.value.time_control_code, () => {
  form.value.time_control_desc = "";
  form.value.timectl_other_desc = "";
  form.value.timectl1_moves = "";
  form.value.timectl1_minutes = "";
  form.value.timectl1_inc_type = "";
  form.value.timectl1_inc_seconds = "";
  form.value.timectl2_moves = "";
  form.value.timectl2_minutes = "";
  form.value.timectl2_inc_type = "";
  form.value.timectl2_inc_seconds = "";
  form.value.timectl_final_minutes = "";
  form.value.timectl_final_inc_type = "";
  form.value.timectl_final_inc_seconds = "";
});

watch(isLongTournament, (isLong) => {
  if (!isLong) {
    form.value.start_date = "";
    form.value.end_date = "";
    form.value.report_per_round = false;
    for (let i = 1; i <= 40; i++) {
      form.value[`round${i}_date`] = "";
      form.value[`round${i}_end_date`] = "";
      form.value[`round${i}_report`] = "";
    }
  } else {
    recalculateReportNumbers();
  }
});

watch(roundsCount, () => {
  recalculateReportNumbers();
});

watch(() => form.value.report_per_round, () => {
  recalculateReportNumbers();
});

// Watch active round date fields reactively
watch(
  () => {
    const count = roundsCount.value;
    const dates = [];
    for (let i = 1; i <= count; i++) {
      dates.push(form.value[`round${i}_date`]);
      dates.push(form.value[`round${i}_end_date`]);
    }
    return dates;
  },
  () => {
    recalculateReportNumbers();
  },
  { deep: true }
);

// localStorage cache for frequently reused fields. The place and the
// website differ per tournament, so they are not kept; the communication
// language is.
const CACHED_FIELDS = [
  'invoice_email', 'invoice_clubnr',
  'country',
  'software', 'software_version',
  'contact_email', 'communication_language'
]
// Values an older version of this page kept; cleared once so they stop
// coming back.
if (typeof window !== 'undefined') {
  try { ['city', 'homepage'].forEach(f => localStorage.removeItem(`fide_${f}`)) } catch (e) {}
}
CACHED_FIELDS.forEach(field => {
  watch(() => form.value[field], val => {
    if (val) localStorage.setItem(`fide_${field}`, val)
    else localStorage.removeItem(`fide_${field}`)
  })
})

const noLicenseArbiters = ref(new Set())
const notFoundArbiters = ref(new Set())
const arbiterInfo = ref({})

// The badge beside an arbiter's name belongs to the arbiter it was looked up
// for. Editing the name or the FIDE ID drops it, so an earlier pick's badge
// ("NA") does not stay beside someone else (Kuijpers, 225070, 25 Nov 2026:
// a player, not in FIDE's arbiter register, shown with another's "NA").
function clearArbiterBadge(nameField) {
  if (arbiterInfo.value[nameField] !== undefined) {
    const info = { ...arbiterInfo.value }
    delete info[nameField]
    arbiterInfo.value = info
  }
  for (const set of [noLicenseArbiters, notFoundArbiters]) {
    if (set.value.has(nameField)) {
      const updated = new Set(set.value)
      updated.delete(nameField)
      set.value = updated
    }
  }
}

// Live arbiters search from kbsb-dataplatform API
const arbiterResults = ref({})
const arbiterSearching = ref({})
const arbiterSearchTimers = {}
const arbiterAbortControllers = {}

function searchArbiter(nameField) {
  clearArbiterBadge(nameField)
  const q = form.value[nameField]
  clearTimeout(arbiterSearchTimers[nameField])
  if (arbiterAbortControllers[nameField]) {
    arbiterAbortControllers[nameField].abort()
  }

  if (!q || q.trim().length < 2) {
    arbiterResults.value = { ...arbiterResults.value, [nameField]: [] }
    return
  }

  arbiterSearchTimers[nameField] = setTimeout(async () => {
    arbiterSearching.value = { ...arbiterSearching.value, [nameField]: true }
    const controller = new AbortController()
    arbiterAbortControllers[nameField] = controller

    try {
      const res = await $backend("arbiters", "search", { q, signal: controller.signal })
      if (form.value[nameField] !== q) return
      const list = (res && res.data && res.data.arbiters) || []
      arbiterResults.value = { ...arbiterResults.value, [nameField]: list.slice(0, 8) }
    } catch (error) {
      if (error.name !== 'CanceledError' && error.code !== 'ERR_CANCELED') {
        console.error(error?.message)
        if (form.value[nameField] === q) {
          arbiterResults.value = { ...arbiterResults.value, [nameField]: [] }
        }
      }
    } finally {
      if (form.value[nameField] === q) {
        arbiterSearching.value = { ...arbiterSearching.value, [nameField]: false }
      }
    }
  }, 120)
}

function selectArbiter(nameField, idField, arbiter) {
  clearArbiterBadge(nameField)
  form.value[nameField] = arbiter.name
  form.value[idField] = String(arbiter.fide_id)
  arbiterResults.value = { ...arbiterResults.value, [nameField]: [] }
  
  // Store badge info (e.g. IA-B, NA, etc.) for UI display only
  const badge = arbiter.license || arbiter.title || ''
  arbiterInfo.value = { ...arbiterInfo.value, [nameField]: badge }

  const updated = new Set(noLicenseArbiters.value)
  if (!arbiter.licensed || !arbiter.active) {
    updated.add(nameField)
  } else {
    updated.delete(nameField)
  }
  noLicenseArbiters.value = updated
}

function hideArbiterResults(nameField) {
  // Delay slightly so click event on dropdown item registers
  setTimeout(() => {
    arbiterResults.value = { ...arbiterResults.value, [nameField]: [] }
  }, 200)
}

function selectTopArbiterResult(nameField, idField) {
  const results = arbiterResults.value[nameField]
  if (results && results.length) {
    selectArbiter(nameField, idField, results[0])
  }
}

async function lookupArbiterById(nameField, idField) {
  const id = String(form.value[idField] || '').trim()
  clearArbiterBadge(nameField)
  if (!id || !/^\d+$/.test(id)) return
  try {
    const res = await $backend("arbiters", "lookup", { fide_id: id })
    if (res && res.data && res.data.success && res.data.arbiter) {
      const arb = res.data.arbiter
      form.value[nameField] = arb.name
      const badge = arb.license || arb.title || ''
      arbiterInfo.value = { ...arbiterInfo.value, [nameField]: badge }
      const updated = new Set(noLicenseArbiters.value)
      if (!arb.licensed || !arb.active) {
        updated.add(nameField)
      } else {
        updated.delete(nameField)
      }
      noLicenseArbiters.value = updated
    }
  } catch (error) {
    // 404: no arbiter under that FIDE ID in FIDE's register. A warning only;
    // the form can still be sent, and the federation checks it.
    if (error?.response?.status === 404 && String(form.value[idField] || '').trim() === id) {
      notFoundArbiters.value = new Set(notFoundArbiters.value).add(nameField)
    } else {
      console.error(error?.message)
    }
  }
}

// Organizer name/ID autofill: unlike arbiters (small local xlsx list, see
// handleFideNameChange/handleFideIdChange above), any FIDE-registered person
// can be a tournament organizer, so this searches the live players_fide
// dataset (kbsb-dataplatform, ~1.9M records) via a debounced typeahead
// instead of a preloaded datalist.
const organizerResults = ref({})
const organizerSearching = ref({})
const organizerSearchTimers = {}
const organizerAbortControllers = {}

function searchOrganizer(nameField) {
  const q = form.value[nameField]
  clearTimeout(organizerSearchTimers[nameField])
  if (organizerAbortControllers[nameField]) {
    organizerAbortControllers[nameField].abort()
  }

  // 1.9M records: 3 chars causes an expensive 4-second full trigram scan. 4+ chars is sub-second.
  if (!q || q.trim().length < 4) {
    organizerResults.value = { ...organizerResults.value, [nameField]: [] }
    return
  }

  organizerSearchTimers[nameField] = setTimeout(async () => {
    organizerSearching.value = { ...organizerSearching.value, [nameField]: true }
    const controller = new AbortController()
    organizerAbortControllers[nameField] = controller

    try {
      const res = await $backend("players_fide", "search", { q, signal: controller.signal })
      if (form.value[nameField] !== q) return
      const players = (res && res.data && res.data.players) || []
      organizerResults.value = { ...organizerResults.value, [nameField]: players.slice(0, 8) }
    } catch (error) {
      if (error.name !== 'CanceledError' && error.code !== 'ERR_CANCELED') {
        console.error(error?.message)
        if (form.value[nameField] === q) {
          organizerResults.value = { ...organizerResults.value, [nameField]: [] }
        }
      }
    } finally {
      if (form.value[nameField] === q) {
        organizerSearching.value = { ...organizerSearching.value, [nameField]: false }
      }
    }
  }, 180)
}

function selectOrganizer(nameField, idField, player) {
  form.value[nameField] = player.name
  form.value[idField] = String(player.fide_id)
  organizerResults.value = { ...organizerResults.value, [nameField]: [] }
}

function hideOrganizerResults(nameField) {
  organizerResults.value = { ...organizerResults.value, [nameField]: [] }
}

// Enter inside a text input submits the enclosing <form> by default -- with
// many required fields still empty elsewhere while someone's mid-search here,
// that native validation jump-to-first-invalid-field reads as "hitting enter
// teleports me to the top of the form". Pick the top match instead (or just
// swallow the keypress if there's nothing to pick).
function selectTopOrganizerResult(nameField, idField) {
  const results = organizerResults.value[nameField]
  if (results && results.length) {
    selectOrganizer(nameField, idField, results[0])
  }
}

async function lookupOrganizerById(nameField, idField) {
  const id = String(form.value[idField] || '').trim()
  if (!id || !/^\d+$/.test(id)) return
  try {
    const res = await $backend("players_fide", "lookup", { fide_id: id })
    if (res && res.data && res.data.success && res.data.player) {
      form.value[nameField] = res.data.player.name
    }
  } catch (error) {
    console.error(error?.message)
  }
}

// data fetching
async function loadFormData() {
  try {
    const reply = await $backend("fide", "formdata")
    translations.value = reply.data.translations;
    lookups.value = reply.data.lookups;
    turnstileSitekey.value = reply.data.turnstile_sitekey || "";
  } catch (error) {
    console.error(error?.message);
    errorText.value = "Failed to load form data from backend.";
  }
}

function clearFormData() {
  form.value = {
    invoice_email: "",
    invoice_clubnr: "",
    fide_laws_followed: "Yes",
    national_championship_143a: "No",
    on_fide_calendar: "No",
    tournament_report: "",
    tournament_type: "Over the Board",
    event_name: "",
    city: "",
    country: "BEL",
    expected_players: "",
    tournament_system: "",
    rounds_reported: "",
    multiple_round_days: "0",
    report_per_round: false,
    report_deadline_ack: false,
    female_only: "No",
    start_date: "",
    end_date: "",
    title_norms: "No",
    gm_wgm_norms: "No",
    chief_arbiter_name: "", chief_arbiter_fide_id: "",
    dep_chief_arbiter1_name: "", dep_chief_arbiter1_fide_id: "",
    dep_chief_arbiter2_name: "", dep_chief_arbiter2_fide_id: "",
    kind_of_arbiters: "",
    arbiter1_name: "", arbiter1_fide_id: "",
    arbiter2_name: "", arbiter2_fide_id: "",
    arbiter3_name: "", arbiter3_fide_id: "",
    arbiter4_name: "", arbiter4_fide_id: "",
    chief_organizer_name: "", chief_organizer_fide_id: "",
    organizer1_name: "", organizer1_fide_id: "",
    organizer2_name: "", organizer2_fide_id: "",
    organizer3_name: "", organizer3_fide_id: "",
    time_control_code: "", time_control_desc: "", timectl_other_desc: "",
    timectl1_moves: "", timectl1_minutes: "", timectl1_inc_type: "", timectl1_inc_seconds: "",
    timectl2_moves: "", timectl2_minutes: "", timectl2_inc_type: "", timectl2_inc_seconds: "",
    timectl_final_minutes: "", timectl_final_inc_type: "", timectl_final_inc_seconds: "",
    max_rating: "",
    age_limit: "", age_limit_value: "",
    all_digital_clocks: "Yes",
    internet_tx: "No", internet_tx_boards: "",
    tiebreak_method: "", tiebreak_other: "",
    software: "", software_other: "", software_version: "",
    pgn_provided: "No",
    contact_email: "", homepage: "", prize_fund: "", remarks: "",
    communication_language: ["nl", "fr"].includes(queryLang) ? queryLang : "en"
  };
  for (let i = 1; i <= 100; i++) {
    form.value[`round${i}_date`] = "";
    form.value[`round${i}_end_date`] = "";
    form.value[`round${i}_report`] = "";
  }
  // Restore cached organizer/club defaults
  CACHED_FIELDS.forEach(field => {
    const cached = localStorage.getItem(`fide_${field}`)
    if (cached !== null) form.value[field] = cached
  })
}

async function submitForm() {
  if (waitingdialog.value || submitCooldown.value) return;
  // the hint above the submit button says what is missing
  if (turnstilePending.value) return;

  const invEmail = (form.value.invoice_email || '').trim();
  if (invEmail !== 'JORIAN.INTERNAL' && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(invEmail)) {
    errorText.value = "Please enter a valid email address for invoice / communication.";
    if (process.client) {
      window.scrollTo({ top: 0, behavior: 'smooth' });
      if (window.parent !== window) {
        window.parent.postMessage({ type: 'kbsb-scroll-to-top' }, '*');
      }
    }
    return;
  }

  const conEmail = (form.value.contact_email || '').trim();
  if (conEmail && conEmail !== 'JORIAN.INTERNAL' && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(conEmail)) {
    errorText.value = "Please enter a valid contact email address.";
    if (process.client) {
      window.scrollTo({ top: 0, behavior: 'smooth' });
      if (window.parent !== window) {
        window.parent.postMessage({ type: 'kbsb-scroll-to-top' }, '*');
      }
    }
    return;
  }

  if (form.value.start_date && form.value.end_date && form.value.end_date < form.value.start_date) {
    errorText.value = tMsg('end_date_order_error');
    if (process.client) {
      window.scrollTo({ top: 0, behavior: 'smooth' });
      if (window.parent !== window) {
        window.parent.postMessage({ type: 'kbsb-scroll-to-top' }, '*');
      }
    }
    return;
  }

  if (isLongTournament.value) {
    for (let i = 1; i <= roundsCount.value; i++) {
      const roundEndError = getRoundEndDateError(i);
      if (roundEndError) {
        errorText.value = roundEndError;
        if (process.client) {
          window.scrollTo({ top: 0, behavior: 'smooth' });
          if (window.parent !== window) {
            window.parent.postMessage({ type: 'kbsb-scroll-to-top' }, '*');
          }
        }
        return;
      }
    }
  }

  if (isSingleReportTooLong.value) {
    errorText.value = tMsg('all_rounds_one_report_period_error');
    if (process.client) {
      window.scrollTo({ top: 0, behavior: 'smooth' });
      if (window.parent !== window) {
        window.parent.postMessage({ type: 'kbsb-scroll-to-top' }, '*');
      }
    }
    return;
  }

  if (criticalReports.value.length && !form.value.report_deadline_ack) {
    errorText.value = tMsg('report_deadline_ack_required').replace('{reports}', criticalReportsText.value);
    if (process.client) {
      window.scrollTo({ top: 0, behavior: 'smooth' });
      if (window.parent !== window) {
        window.parent.postMessage({ type: 'kbsb-scroll-to-top' }, '*');
      }
    }
    return;
  }

  if (ratingRequirement.value !== 'ok') {
    let confirmKey = '';
    if (ratingRequirement.value === 'not_rateable') confirmKey = 'fide_under_60_confirm';
    else if (ratingRequirement.value === 'require_1800') confirmKey = 'fide_under_90_confirm';
    else if (ratingRequirement.value === 'require_2400') confirmKey = 'fide_under_120_confirm';
    
    if (confirmKey) {
      const proceed = confirm(tMsg(confirmKey));
      if (!proceed) return;
    }
  }
  waitingdialog.value = true;
  submitCooldown.value = true;
  errorText.value = "";
  try {
    const response = await $backend("fide", "generate", {
      locale: lang.value,
      formdata: form.value,
      turnstile_token: turnstileToken.value,
    })
    // The registration reached fide@ even when a copy did not reach the
    // organiser, so this stays a success, with a notice naming the address.
    const failedCopies = response?.headers?.["x-confirmation-failed"];
    confirmationFailed.value = failedCopies ? decodeURIComponent(failedCopies) : "";
    // Clear the form data immediately on success so it cannot be resubmitted
    clearFormData();
    submitted.value = true;
    if (process.client) {
      window.scrollTo({ top: 0, behavior: 'smooth' });
      if (window.parent !== window) {
        window.parent.postMessage({ type: 'kbsb-scroll-to-top' }, '*');
      }
    }

  } catch (error) {
    console.error(error?.message);
    // The request asks for a file (responseType "blob"), so the backend's JSON
    // error arrives as a Blob the shared interceptor cannot read, and its text
    // falls back to "General server error". A 5xx from this endpoint means the
    // registration email was not sent, so say exactly that, and what to do.
    const serverError = error?.code >= 500 && error?.code < 600;
    // A refused security check names its message key in a header, since
    // the JSON body is out of reach here; nothing was sent then.
    const fideError = error?.headers?.["x-fide-error"];
    errorText.value = fideError
      ? tMsg(fideError)
      : serverError
        ? tMsg('send_failed')
        : (error?.message || tMsg('send_failed'));
    // the token was used up by this submit
    resetTurnstile();
    if (process.client && window.parent !== window) {
      window.parent.postMessage({ type: 'kbsb-scroll-to-top' }, '*');
    }
  } finally {
    waitingdialog.value = false;
    // 5-second cooldown to guard against fast re-submits
    setTimeout(() => {
      submitCooldown.value = false;
    }, 5000);
  }
}

// The clear button: asks first, then empties the form. The remembered
// club details (invoice, country, software, contact, language) come back,
// as on a fresh visit.
function confirmClearForm() {
  if (!window.confirm(tUI('clear_form_confirm'))) return
  clearFormData()
  errorText.value = ""
}

function resetForm() {
  clearFormData();
  submitted.value = false;
  confirmationFailed.value = "";
  if (process.client && window.parent !== window) {
    window.parent.postMessage({ type: 'kbsb-scroll-to-top' }, '*');
  }
}
onMounted(() => {
  loadFormData();
  // Restore cached field values from localStorage
  CACHED_FIELDS.forEach(field => {
    const cached = localStorage.getItem(`fide_${field}`)
    if (cached !== null) form.value[field] = cached
  })

  // Send message to parent iframe if embedded
  if (typeof window !== "undefined" && window.parent !== window) {
    const postHeight = () => {
      const shell = document.querySelector('.form-shell');
      const baseHeight = shell ? Math.ceil(shell.getBoundingClientRect().height) : document.body.scrollHeight;
      const h = baseHeight + 45; // 45px buffer for margins, padding, and focus rings
      window.parent.postMessage({
        type: "kbsb-iframe-resize",
        height: h
      }, "*")
    };

    const resizeObserver = new ResizeObserver(() => {
      postHeight();
    })
    resizeObserver.observe(document.body)
    nextTick(() => postHeight())

    onUnmounted(() => {
      resizeObserver.disconnect()
    })
  }
});

watch([submitted, translations], async () => {
  await nextTick();
  if (typeof window !== "undefined" && window.parent !== window) {
    const shell = document.querySelector('.form-shell');
    const baseHeight = shell ? Math.ceil(shell.getBoundingClientRect().height) : document.body.scrollHeight;
    const h = baseHeight + 45;
    window.parent.postMessage({
      type: "kbsb-iframe-resize",
      height: h
    }, "*");
  }
});

definePageMeta({
  layout: "nomenu",
});
</script>

<template>
  <div v-if="!translations" class="form-shell" style="text-align: center; padding: 3rem;">
    <div v-if="errorText" class="error">{{ errorText }}</div>
    <div v-else>Loading...</div>
  </div>
  <div v-else-if="submitted" class="form-shell" style="text-align: center; padding: 3.5rem 2rem; display: flex; flex-direction: column; align-items: center; justify-content: center;">
    <div style="width: 80px; height: 80px; background-color: var(--accent, #2e7d32); color: white; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 3rem; margin-bottom: 2rem; box-shadow: 0 10px 25px rgba(46, 125, 50, 0.3);">✓</div>
    <h2 style="font-size: 1.6rem; font-weight: 700; color: var(--text, #111827); margin-bottom: 1rem;">
      {{ tUI('submitted_title') }}
    </h2>
    <p style="font-size: 1.05rem; color: var(--muted, #4b5563); max-width: 600px; margin: 0 auto 2.5rem; line-height: 1.6;">
      {{ tUI('submitted_msg') }}
    </p>
    <p v-if="confirmationFailed" style="font-size: 1rem; color: #92400e; background-color: #fffbeb; border: 1px solid #fcd34d; border-radius: 8px; max-width: 600px; margin: 0 auto 2.5rem; padding: 0.9rem 1.1rem; line-height: 1.5;">
      {{ tMsg('confirmation_failed').replace('{emails}', confirmationFailed) }}
    </p>
    <button @click="resetForm" style="padding: 0.6rem 1.8rem; font-weight: 600; border-radius: 999px; border: none; background-color: var(--accent, #2e7d32); color: #ffffff; cursor: pointer; transition: background-color 0.2s;">
      {{ tUI('back_btn') }}
    </button>
  </div>
  <div v-else class="form-shell">
    <div class="shell-header">
      <h1>{{ tUI('title') }}</h1>
      <button type="button" class="clear-btn" @click="confirmClearForm">{{ tUI('clear_form') }}</button>
    </div>

    <p class="note" v-html="tUI('mandatory_note')"></p>
    
    <div v-if="errorText" class="error">{{ errorText }}</div>
    <div v-if="waitingdialog" class="warning">Processing...</div>

    <form @submit.prevent="submitForm">
      <label>
        <span class="required-label">{{ tField('invoice_email') }}</span>
        <input type="text" v-model="form.invoice_email" autocomplete="email" inputmode="email" required>
      </label>
      <label>
        <span class="required-label">{{ tField('invoice_clubnr') }}</span>
        <input type="text" v-model="form.invoice_clubnr" required>
      </label>
      <label>
        <span class="required-label">{{ tField('communication_language') }}</span>
        <select v-model="form.communication_language" required>
          <option value="nl">Nederlands</option>
          <option value="fr">Français</option>
          <option value="en">English</option>
        </select>
        <span style="font-size: 0.8rem; color: var(--muted); margin-top: 0.25rem; font-style: italic;">
          {{ tUI('communication_language_hint') }}
        </span>
      </label>

      <div class="group-title">{{ tCat('tournament_info') }}</div>
      <p class="note" style="margin-top: 0.5rem; margin-bottom: 1rem; font-style: italic;">{{ tUI('fide_laws_note') }}</p>

      <label>
        <span class="required-label">{{ tField('national_championship_143a') }}</span>
        <select v-model="form.national_championship_143a" required>
          <option value="">{{ tUI('select_placeholder') }}</option>
          <option v-for="opt in lookups.yes_no" :key="opt" :value="opt">{{ tOptYesNo(opt) }}</option>
        </select>
      </label>
      <label>
        <span class="required-label">{{ tField('on_fide_calendar') }}</span>
        <select v-model="form.on_fide_calendar" required>
          <option value="">{{ tUI('select_placeholder') }}</option>
          <option v-for="opt in lookups.yes_no" :key="opt" :value="opt">{{ tOptYesNo(opt) }}</option>
        </select>
      </label>
      <label>
        <span class="required-label">{{ tField('tournament_report') }}</span>
        <select v-model="form.tournament_report" required>
          <option value="">{{ tUI('select_placeholder') }}</option>
          <option v-for="opt in lookups.tournament_report_options" :key="opt" :value="opt">{{ opt }}</option>
        </select>
      </label>
      <label>
        <span class="required-label">{{ tField('tournament_type') }}</span>
        <select v-model="form.tournament_type" required>
          <option value="">{{ tUI('select_placeholder') }}</option>
          <option value="Hybrid">Hybrid</option>
          <option value="Over the Board">Over the Board</option>
        </select>
      </label>
      <label>
        <span class="required-label">{{ tField('event_name') }}</span>
        <input type="text" v-model="form.event_name" :class="{ 'input-error': eventNameHasIllegalChars }" required>
        <div v-if="eventNameHasIllegalChars" style="color: var(--error); font-size: 0.85rem; margin-top: 0.25rem; font-weight: 600;">
          ⚠ Illegal characters detected. Only letters A–Z, numbers, hyphens (-), and spaces are allowed.
        </div>
        <div style="font-size: 0.8rem; color: var(--muted); margin-top: 0.25rem; font-style: italic;">
          {{ tUI('event_name_hint') }}
        </div>
      </label>
      <label>
        <span class="required-label">{{ tField('city') }}</span>
        <input type="text" v-model="form.city" required>
      </label>
      <label>
        <span class="required-label">{{ tField('expected_players') }}</span>
        <input type="text" v-digits v-model="form.expected_players" maxlength="4" required>
        <div style="font-size: 0.8rem; color: var(--muted); margin-top: 0.25rem; font-style: italic;">
          {{ tUI('expected_players_hint') }}
        </div>
      </label>
      <label>
        <span class="required-label">{{ tField('tournament_system') }}</span>
        <select v-model="form.tournament_system" required>
          <option value="">{{ tUI('select_placeholder') }}</option>
          <option v-for="opt in lookups.tournament_system_options" :key="opt" :value="opt">{{ opt }}</option>
        </select>
      </label>
      <label>
        <span class="required-label">{{ tField('rounds_reported') }}</span>
        <input type="text" v-digits v-model="form.rounds_reported" maxlength="2" required>
      </label>
      
      <div v-if="isLongTournament" id="long-tournament-block">
        <div class="group-title">{{ tCat('long_tournament_rounds') }}</div>
        <div v-if="isLateRegistration" style="color: #d97706; font-size: 0.85rem; margin-top: 0.25rem; margin-bottom: 0.5rem; font-weight: 500;">
          ⚠ {{ tUI('start_date_14days_warning') }}
        </div>
        <label style="display: flex; align-items: flex-start; gap: 0.5rem; margin-bottom: 0.75rem;">
          <input type="checkbox" v-model="form.report_per_round" style="width: auto; margin-top: 0.2rem;">
          <span>
            {{ tField('report_per_round') }}
            <span style="display: block; font-size: 0.8rem; color: var(--muted); font-style: italic;">
              {{ tUI('report_per_round_hint') }}
            </span>
          </span>
        </label>
        <div style="font-size: 0.8rem; color: var(--muted); margin-bottom: 0.5rem; font-style: italic;">
          {{ tUI('round_end_date_hint') }}
        </div>
        <div id="rounds-container">
          <div class="round-row active" v-for="i in roundsCount" :key="i">
            <label>
              <span class="required-label">{{ tField('round_date').replace('{num}', i) }}</span>
              <input type="date" v-model="form[`round${i}_date`]" required>
              <div v-if="getRoundDateError(i)" class="error-msg" style="color: var(--error); font-size: 0.85rem; margin-top: 0.25rem; font-weight: 500;">
                {{ getRoundDateError(i) }}
              </div>
            </label>
            <label>
              <span>{{ tField('round_end_date').replace('{num}', i) }}</span>
              <input type="date" v-model="form[`round${i}_end_date`]" :min="form[`round${i}_date`]">
              <div v-if="getRoundEndDateError(i)" class="error-msg" style="color: var(--error); font-size: 0.85rem; margin-top: 0.25rem; font-weight: 500;">
                {{ getRoundEndDateError(i) }}
              </div>
              <div v-else-if="getRoundEndDateWarning(i)" class="report-deadline-warning" style="margin-top: 0.25rem;">
                ⚠ {{ getRoundEndDateWarning(i) }}
              </div>
            </label>
            <label>
              <span class="required-label">{{ tField('round_report').replace('{num}', i) }}</span>
              <input type="text" v-digits v-model="form[`round${i}_report`]" min="1" required readonly>
            </label>
            <div v-if="reportLinesByLastRound[i]" class="report-deadline">
              <div v-if="reportLinesByLastRound[i].expected" class="report-deadline-expected">{{ reportLinesByLastRound[i].expected }}</div>
              <div v-if="reportLinesByLastRound[i].warning" class="report-deadline-warning">
                ⚠ {{ reportLinesByLastRound[i].warning }}
              </div>
            </div>
          </div>
        </div>
      </div>

      <label>
        <span class="required-label">{{ tField('female_only') }}</span>
        <select v-model="form.female_only" required>
          <option value="">{{ tUI('select_placeholder') }}</option>
          <option v-for="opt in lookups.yes_no" :key="opt" :value="opt">{{ tOptYesNo(opt) }}</option>
        </select>
      </label>
      <label v-if="!isLongTournament">
        <span class="required-label">{{ tField('start_date') }}</span>
        <input type="date" v-model="form.start_date" required>
        <div v-if="isLateRegistration" style="color: #d97706; font-size: 0.85rem; margin-top: 0.25rem; font-weight: 500;">
          ⚠ {{ tUI('start_date_14days_warning') }}
        </div>
      </label>
      <label v-if="!isLongTournament">
        <span class="required-label">{{ tField('end_date') }}</span>
        <input type="date" v-model="form.end_date" :min="form.start_date" required>
        <div v-if="form.start_date && form.end_date && form.end_date < form.start_date" style="color: var(--error); font-size: 0.85rem; margin-top: 0.25rem; font-weight: 500;">
          ⚠ {{ tMsg('end_date_order_error') }}
        </div>
        <div v-if="isSingleReportTooLong" style="color: var(--error); font-size: 0.85rem; margin-top: 0.25rem; font-weight: 500;">
          ⚠ {{ tMsg('all_rounds_one_report_period_error') }}
        </div>
        <div v-if="tournamentReportLines" class="report-deadline">
          <div v-if="tournamentReportLines.expected" class="report-deadline-expected">{{ tournamentReportLines.expected }}</div>
          <div v-if="tournamentReportLines.warning" class="report-deadline-warning">
            ⚠ {{ tournamentReportLines.warning }}
          </div>
        </div>
      </label>
      <label>
        <span class="required-label">{{ tField('title_norms') }}</span>
        <select v-model="form.title_norms" required>
          <option value="">{{ tUI('select_placeholder') }}</option>
          <option v-for="opt in lookups.yes_no" :key="opt" :value="opt">{{ tOptYesNo(opt) }}</option>
        </select>
      </label>
      <label>
        <span class="required-label">{{ tField('gm_wgm_norms') }}</span>
        <select v-model="form.gm_wgm_norms" required>
          <option value="">{{ tUI('select_placeholder') }}</option>
          <option v-for="opt in lookups.yes_no" :key="opt" :value="opt">{{ tOptYesNo(opt) }}</option>
        </select>
      </label>

      <div class="group-title">{{ tCat('arbiters') }}</div>

      <div class="person-row">
        <label style="position: relative;">
          <span class="required-label">
            {{ tField('chief_arbiter_name') }}
            <span v-if="arbiterSearching['chief_arbiter_name']" class="organizer-searching-hint">…</span>
          </span>
          <div class="input-with-badge">
            <input type="text" v-model="form.chief_arbiter_name" autocomplete="off" @input="searchArbiter('chief_arbiter_name')" @blur="hideArbiterResults('chief_arbiter_name')" @keydown.enter.prevent="selectTopArbiterResult('chief_arbiter_name', 'chief_arbiter_fide_id')" required>
            <span v-if="arbiterInfo['chief_arbiter_name'] && !noLicenseArbiters.has('chief_arbiter_name')" class="arbiter-pill">{{ arbiterInfo['chief_arbiter_name'] }}</span>
            <span v-if="noLicenseArbiters.has('chief_arbiter_name')" class="arbiter-pill no-license">⚠ No license</span>
          </div>
          <small v-if="notFoundArbiters.has('chief_arbiter_name')" class="arbiter-note">{{ tMsg('arbiter_not_in_register') }}</small>
          <ul v-if="arbiterResults['chief_arbiter_name'] && arbiterResults['chief_arbiter_name'].length" class="organizer-dropdown">
            <li v-for="a in arbiterResults['chief_arbiter_name']" :key="a.fide_id" @mousedown.prevent="selectArbiter('chief_arbiter_name', 'chief_arbiter_fide_id', a)">
              {{ a.name }} <span class="organizer-dropdown-meta">{{ a.fed }} · {{ a.title || 'Arbiter' }} · {{ a.licensed ? 'Licensed' : 'No License' }} · {{ a.fide_id }}</span>
            </li>
          </ul>
        </label>
        <label><span class="required-label">{{ tField('chief_arbiter_fide_id') }}</span>
          <input type="text" v-model="form.chief_arbiter_fide_id" inputmode="numeric" pattern="[0-9]*" :title="tMsg('fide_id_digits_only')" @input="clearArbiterBadge('chief_arbiter_name')" @blur="lookupArbiterById('chief_arbiter_name', 'chief_arbiter_fide_id')" @keydown.enter.prevent="lookupArbiterById('chief_arbiter_name', 'chief_arbiter_fide_id')" required>
        </label>
      </div>

      <div class="person-row">
        <label style="position: relative;">
          <span>
            {{ tField('dep_chief_arbiter1_name') }}
            <span v-if="arbiterSearching['dep_chief_arbiter1_name']" class="organizer-searching-hint">…</span>
          </span>
          <div class="input-with-badge">
            <input type="text" v-model="form.dep_chief_arbiter1_name" autocomplete="off" @input="searchArbiter('dep_chief_arbiter1_name')" @blur="hideArbiterResults('dep_chief_arbiter1_name')" @keydown.enter.prevent="selectTopArbiterResult('dep_chief_arbiter1_name', 'dep_chief_arbiter1_fide_id')">
            <span v-if="arbiterInfo['dep_chief_arbiter1_name'] && !noLicenseArbiters.has('dep_chief_arbiter1_name')" class="arbiter-pill">{{ arbiterInfo['dep_chief_arbiter1_name'] }}</span>
            <span v-if="noLicenseArbiters.has('dep_chief_arbiter1_name')" class="arbiter-pill no-license">⚠ No license</span>
          </div>
          <small v-if="notFoundArbiters.has('dep_chief_arbiter1_name')" class="arbiter-note">{{ tMsg('arbiter_not_in_register') }}</small>
          <ul v-if="arbiterResults['dep_chief_arbiter1_name'] && arbiterResults['dep_chief_arbiter1_name'].length" class="organizer-dropdown">
            <li v-for="a in arbiterResults['dep_chief_arbiter1_name']" :key="a.fide_id" @mousedown.prevent="selectArbiter('dep_chief_arbiter1_name', 'dep_chief_arbiter1_fide_id', a)">
              {{ a.name }} <span class="organizer-dropdown-meta">{{ a.fed }} · {{ a.title || 'Arbiter' }} · {{ a.licensed ? 'Licensed' : 'No License' }} · {{ a.fide_id }}</span>
            </li>
          </ul>
        </label>
        <label><span>{{ tField('dep_chief_arbiter1_fide_id') }}</span>
          <input type="text" v-model="form.dep_chief_arbiter1_fide_id" inputmode="numeric" pattern="[0-9]*" :title="tMsg('fide_id_digits_only')" @input="clearArbiterBadge('dep_chief_arbiter1_name')" @blur="lookupArbiterById('dep_chief_arbiter1_name', 'dep_chief_arbiter1_fide_id')" @keydown.enter.prevent="lookupArbiterById('dep_chief_arbiter1_name', 'dep_chief_arbiter1_fide_id')">
        </label>
      </div>

      <div class="person-row">
        <label style="position: relative;">
          <span>
            {{ tField('dep_chief_arbiter2_name') }}
            <span v-if="arbiterSearching['dep_chief_arbiter2_name']" class="organizer-searching-hint">…</span>
          </span>
          <div class="input-with-badge">
            <input type="text" v-model="form.dep_chief_arbiter2_name" autocomplete="off" @input="searchArbiter('dep_chief_arbiter2_name')" @blur="hideArbiterResults('dep_chief_arbiter2_name')" @keydown.enter.prevent="selectTopArbiterResult('dep_chief_arbiter2_name', 'dep_chief_arbiter2_fide_id')">
            <span v-if="arbiterInfo['dep_chief_arbiter2_name'] && !noLicenseArbiters.has('dep_chief_arbiter2_name')" class="arbiter-pill">{{ arbiterInfo['dep_chief_arbiter2_name'] }}</span>
            <span v-if="noLicenseArbiters.has('dep_chief_arbiter2_name')" class="arbiter-pill no-license">⚠ No license</span>
          </div>
          <small v-if="notFoundArbiters.has('dep_chief_arbiter2_name')" class="arbiter-note">{{ tMsg('arbiter_not_in_register') }}</small>
          <ul v-if="arbiterResults['dep_chief_arbiter2_name'] && arbiterResults['dep_chief_arbiter2_name'].length" class="organizer-dropdown">
            <li v-for="a in arbiterResults['dep_chief_arbiter2_name']" :key="a.fide_id" @mousedown.prevent="selectArbiter('dep_chief_arbiter2_name', 'dep_chief_arbiter2_fide_id', a)">
              {{ a.name }} <span class="organizer-dropdown-meta">{{ a.fed }} · {{ a.title || 'Arbiter' }} · {{ a.licensed ? 'Licensed' : 'No License' }} · {{ a.fide_id }}</span>
            </li>
          </ul>
        </label>
        <label><span>{{ tField('dep_chief_arbiter2_fide_id') }}</span>
          <input type="text" v-model="form.dep_chief_arbiter2_fide_id" inputmode="numeric" pattern="[0-9]*" :title="tMsg('fide_id_digits_only')" @input="clearArbiterBadge('dep_chief_arbiter2_name')" @blur="lookupArbiterById('dep_chief_arbiter2_name', 'dep_chief_arbiter2_fide_id')" @keydown.enter.prevent="lookupArbiterById('dep_chief_arbiter2_name', 'dep_chief_arbiter2_fide_id')">
        </label>
      </div>

      <label>
        <span>{{ tField('kind_of_arbiters') }}</span>
        <select v-model="form.kind_of_arbiters">
          <option value="">{{ tUI('select_placeholder') }}</option>
          <option v-for="opt in lookups.kind_of_arbiters_options" :key="opt" :value="opt">{{ opt }}</option>
        </select>
      </label>

      <div class="person-row">
        <label style="position: relative;">
          <span>
            {{ tField('arbiter1_name') }}
            <span v-if="arbiterSearching['arbiter1_name']" class="organizer-searching-hint">…</span>
          </span>
          <div class="input-with-badge">
            <input type="text" v-model="form.arbiter1_name" autocomplete="off" @input="searchArbiter('arbiter1_name')" @blur="hideArbiterResults('arbiter1_name')" @keydown.enter.prevent="selectTopArbiterResult('arbiter1_name', 'arbiter1_fide_id')">
            <span v-if="arbiterInfo['arbiter1_name'] && !noLicenseArbiters.has('arbiter1_name')" class="arbiter-pill">{{ arbiterInfo['arbiter1_name'] }}</span>
            <span v-if="noLicenseArbiters.has('arbiter1_name')" class="arbiter-pill no-license">⚠ No license</span>
          </div>
          <small v-if="notFoundArbiters.has('arbiter1_name')" class="arbiter-note">{{ tMsg('arbiter_not_in_register') }}</small>
          <ul v-if="arbiterResults['arbiter1_name'] && arbiterResults['arbiter1_name'].length" class="organizer-dropdown">
            <li v-for="a in arbiterResults['arbiter1_name']" :key="a.fide_id" @mousedown.prevent="selectArbiter('arbiter1_name', 'arbiter1_fide_id', a)">
              {{ a.name }} <span class="organizer-dropdown-meta">{{ a.fed }} · {{ a.title || 'Arbiter' }} · {{ a.licensed ? 'Licensed' : 'No License' }} · {{ a.fide_id }}</span>
            </li>
          </ul>
        </label>
        <label><span>{{ tField('arbiter1_fide_id') }}</span><input type="text" v-model="form.arbiter1_fide_id" inputmode="numeric" pattern="[0-9]*" :title="tMsg('fide_id_digits_only')" @input="clearArbiterBadge('arbiter1_name')" @blur="lookupArbiterById('arbiter1_name', 'arbiter1_fide_id')" @keydown.enter.prevent="lookupArbiterById('arbiter1_name', 'arbiter1_fide_id')"></label>
      </div>
      <div class="person-row">
        <label style="position: relative;">
          <span>
            {{ tField('arbiter2_name') }}
            <span v-if="arbiterSearching['arbiter2_name']" class="organizer-searching-hint">…</span>
          </span>
          <div class="input-with-badge">
            <input type="text" v-model="form.arbiter2_name" autocomplete="off" @input="searchArbiter('arbiter2_name')" @blur="hideArbiterResults('arbiter2_name')" @keydown.enter.prevent="selectTopArbiterResult('arbiter2_name', 'arbiter2_fide_id')">
            <span v-if="arbiterInfo['arbiter2_name'] && !noLicenseArbiters.has('arbiter2_name')" class="arbiter-pill">{{ arbiterInfo['arbiter2_name'] }}</span>
            <span v-if="noLicenseArbiters.has('arbiter2_name')" class="arbiter-pill no-license">⚠ No license</span>
          </div>
          <small v-if="notFoundArbiters.has('arbiter2_name')" class="arbiter-note">{{ tMsg('arbiter_not_in_register') }}</small>
          <ul v-if="arbiterResults['arbiter2_name'] && arbiterResults['arbiter2_name'].length" class="organizer-dropdown">
            <li v-for="a in arbiterResults['arbiter2_name']" :key="a.fide_id" @mousedown.prevent="selectArbiter('arbiter2_name', 'arbiter2_fide_id', a)">
              {{ a.name }} <span class="organizer-dropdown-meta">{{ a.fed }} · {{ a.title || 'Arbiter' }} · {{ a.licensed ? 'Licensed' : 'No License' }} · {{ a.fide_id }}</span>
            </li>
          </ul>
        </label>
        <label><span>{{ tField('arbiter2_fide_id') }}</span><input type="text" v-model="form.arbiter2_fide_id" inputmode="numeric" pattern="[0-9]*" :title="tMsg('fide_id_digits_only')" @input="clearArbiterBadge('arbiter2_name')" @blur="lookupArbiterById('arbiter2_name', 'arbiter2_fide_id')" @keydown.enter.prevent="lookupArbiterById('arbiter2_name', 'arbiter2_fide_id')"></label>
      </div>
      <div class="person-row">
        <label style="position: relative;">
          <span>
            {{ tField('arbiter3_name') }}
            <span v-if="arbiterSearching['arbiter3_name']" class="organizer-searching-hint">…</span>
          </span>
          <div class="input-with-badge">
            <input type="text" v-model="form.arbiter3_name" autocomplete="off" @input="searchArbiter('arbiter3_name')" @blur="hideArbiterResults('arbiter3_name')" @keydown.enter.prevent="selectTopArbiterResult('arbiter3_name', 'arbiter3_fide_id')">
            <span v-if="arbiterInfo['arbiter3_name'] && !noLicenseArbiters.has('arbiter3_name')" class="arbiter-pill">{{ arbiterInfo['arbiter3_name'] }}</span>
            <span v-if="noLicenseArbiters.has('arbiter3_name')" class="arbiter-pill no-license">⚠ No license</span>
          </div>
          <small v-if="notFoundArbiters.has('arbiter3_name')" class="arbiter-note">{{ tMsg('arbiter_not_in_register') }}</small>
          <ul v-if="arbiterResults['arbiter3_name'] && arbiterResults['arbiter3_name'].length" class="organizer-dropdown">
            <li v-for="a in arbiterResults['arbiter3_name']" :key="a.fide_id" @mousedown.prevent="selectArbiter('arbiter3_name', 'arbiter3_fide_id', a)">
              {{ a.name }} <span class="organizer-dropdown-meta">{{ a.fed }} · {{ a.title || 'Arbiter' }} · {{ a.licensed ? 'Licensed' : 'No License' }} · {{ a.fide_id }}</span>
            </li>
          </ul>
        </label>
        <label><span>{{ tField('arbiter3_fide_id') }}</span><input type="text" v-model="form.arbiter3_fide_id" inputmode="numeric" pattern="[0-9]*" :title="tMsg('fide_id_digits_only')" @input="clearArbiterBadge('arbiter3_name')" @blur="lookupArbiterById('arbiter3_name', 'arbiter3_fide_id')" @keydown.enter.prevent="lookupArbiterById('arbiter3_name', 'arbiter3_fide_id')"></label>
      </div>
      <div class="person-row">
        <label style="position: relative;">
          <span>
            {{ tField('arbiter4_name') }}
            <span v-if="arbiterSearching['arbiter4_name']" class="organizer-searching-hint">…</span>
          </span>
          <div class="input-with-badge">
            <input type="text" v-model="form.arbiter4_name" autocomplete="off" @input="searchArbiter('arbiter4_name')" @blur="hideArbiterResults('arbiter4_name')" @keydown.enter.prevent="selectTopArbiterResult('arbiter4_name', 'arbiter4_fide_id')">
            <span v-if="arbiterInfo['arbiter4_name'] && !noLicenseArbiters.has('arbiter4_name')" class="arbiter-pill">{{ arbiterInfo['arbiter4_name'] }}</span>
            <span v-if="noLicenseArbiters.has('arbiter4_name')" class="arbiter-pill no-license">⚠ No license</span>
          </div>
          <small v-if="notFoundArbiters.has('arbiter4_name')" class="arbiter-note">{{ tMsg('arbiter_not_in_register') }}</small>
          <ul v-if="arbiterResults['arbiter4_name'] && arbiterResults['arbiter4_name'].length" class="organizer-dropdown">
            <li v-for="a in arbiterResults['arbiter4_name']" :key="a.fide_id" @mousedown.prevent="selectArbiter('arbiter4_name', 'arbiter4_fide_id', a)">
              {{ a.name }} <span class="organizer-dropdown-meta">{{ a.fed }} · {{ a.title || 'Arbiter' }} · {{ a.licensed ? 'Licensed' : 'No License' }} · {{ a.fide_id }}</span>
            </li>
          </ul>
        </label>
        <label><span>{{ tField('arbiter4_fide_id') }}</span><input type="text" v-model="form.arbiter4_fide_id" inputmode="numeric" pattern="[0-9]*" :title="tMsg('fide_id_digits_only')" @input="clearArbiterBadge('arbiter4_name')" @blur="lookupArbiterById('arbiter4_name', 'arbiter4_fide_id')" @keydown.enter.prevent="lookupArbiterById('arbiter4_name', 'arbiter4_fide_id')"></label>
      </div>

      <div style="grid-column: 1 / -1; font-size: 0.85rem; color: var(--muted); margin-top: -0.25rem; font-style: italic;">{{ tUI('more_arbiters_note') }}</div>

      <div class="group-title">{{ tCat('organizers') }}</div>

      <div class="person-row">
        <label style="position: relative;">
          <span class="required-label">{{ tField('chief_organizer_name') }}<span v-if="organizerSearching['chief_organizer_name']" class="organizer-searching-hint">…</span></span>
          <input type="text" v-model="form.chief_organizer_name" autocomplete="off" @input="searchOrganizer('chief_organizer_name')" @blur="hideOrganizerResults('chief_organizer_name')" @keydown.enter.prevent="selectTopOrganizerResult('chief_organizer_name', 'chief_organizer_fide_id')" required>
          <ul v-if="organizerResults['chief_organizer_name'] && organizerResults['chief_organizer_name'].length" class="organizer-dropdown">
            <li v-for="p in organizerResults['chief_organizer_name']" :key="p.fide_id" @mousedown.prevent="selectOrganizer('chief_organizer_name', 'chief_organizer_fide_id', p)">
              {{ p.name }} <span class="organizer-dropdown-meta">{{ p.fed }} · {{ p.fide_id }}</span>
            </li>
          </ul>
        </label>
        <label><span class="required-label">{{ tField('chief_organizer_fide_id') }}</span><input type="text" v-model="form.chief_organizer_fide_id" inputmode="numeric" pattern="[0-9]*" :title="tMsg('fide_id_digits_only')" @blur="lookupOrganizerById('chief_organizer_name', 'chief_organizer_fide_id')" @keydown.enter.prevent="lookupOrganizerById('chief_organizer_name', 'chief_organizer_fide_id')" required></label>
      </div>
      <div class="person-row">
        <label style="position: relative;">
          <span>{{ tField('organizer1_name') }}<span v-if="organizerSearching['organizer1_name']" class="organizer-searching-hint">…</span></span>
          <input type="text" v-model="form.organizer1_name" autocomplete="off" @input="searchOrganizer('organizer1_name')" @blur="hideOrganizerResults('organizer1_name')" @keydown.enter.prevent="selectTopOrganizerResult('organizer1_name', 'organizer1_fide_id')">
          <ul v-if="organizerResults['organizer1_name'] && organizerResults['organizer1_name'].length" class="organizer-dropdown">
            <li v-for="p in organizerResults['organizer1_name']" :key="p.fide_id" @mousedown.prevent="selectOrganizer('organizer1_name', 'organizer1_fide_id', p)">
              {{ p.name }} <span class="organizer-dropdown-meta">{{ p.fed }} · {{ p.fide_id }}</span>
            </li>
          </ul>
        </label>
        <label><span>{{ tField('organizer1_fide_id') }}</span><input type="text" v-model="form.organizer1_fide_id" inputmode="numeric" pattern="[0-9]*" :title="tMsg('fide_id_digits_only')" @blur="lookupOrganizerById('organizer1_name', 'organizer1_fide_id')" @keydown.enter.prevent="lookupOrganizerById('organizer1_name', 'organizer1_fide_id')"></label>
      </div>
      <div class="person-row">
        <label style="position: relative;">
          <span>{{ tField('organizer2_name') }}<span v-if="organizerSearching['organizer2_name']" class="organizer-searching-hint">…</span></span>
          <input type="text" v-model="form.organizer2_name" autocomplete="off" @input="searchOrganizer('organizer2_name')" @blur="hideOrganizerResults('organizer2_name')" @keydown.enter.prevent="selectTopOrganizerResult('organizer2_name', 'organizer2_fide_id')">
          <ul v-if="organizerResults['organizer2_name'] && organizerResults['organizer2_name'].length" class="organizer-dropdown">
            <li v-for="p in organizerResults['organizer2_name']" :key="p.fide_id" @mousedown.prevent="selectOrganizer('organizer2_name', 'organizer2_fide_id', p)">
              {{ p.name }} <span class="organizer-dropdown-meta">{{ p.fed }} · {{ p.fide_id }}</span>
            </li>
          </ul>
        </label>
        <label><span>{{ tField('organizer2_fide_id') }}</span><input type="text" v-model="form.organizer2_fide_id" inputmode="numeric" pattern="[0-9]*" :title="tMsg('fide_id_digits_only')" @blur="lookupOrganizerById('organizer2_name', 'organizer2_fide_id')" @keydown.enter.prevent="lookupOrganizerById('organizer2_name', 'organizer2_fide_id')"></label>
      </div>
      <div class="person-row">
        <label style="position: relative;">
          <span>{{ tField('organizer3_name') }}<span v-if="organizerSearching['organizer3_name']" class="organizer-searching-hint">…</span></span>
          <input type="text" v-model="form.organizer3_name" autocomplete="off" @input="searchOrganizer('organizer3_name')" @blur="hideOrganizerResults('organizer3_name')" @keydown.enter.prevent="selectTopOrganizerResult('organizer3_name', 'organizer3_fide_id')">
          <ul v-if="organizerResults['organizer3_name'] && organizerResults['organizer3_name'].length" class="organizer-dropdown">
            <li v-for="p in organizerResults['organizer3_name']" :key="p.fide_id" @mousedown.prevent="selectOrganizer('organizer3_name', 'organizer3_fide_id', p)">
              {{ p.name }} <span class="organizer-dropdown-meta">{{ p.fed }} · {{ p.fide_id }}</span>
            </li>
          </ul>
        </label>
        <label><span>{{ tField('organizer3_fide_id') }}</span><input type="text" v-model="form.organizer3_fide_id" inputmode="numeric" pattern="[0-9]*" :title="tMsg('fide_id_digits_only')" @blur="lookupOrganizerById('organizer3_name', 'organizer3_fide_id')" @keydown.enter.prevent="lookupOrganizerById('organizer3_name', 'organizer3_fide_id')"></label>
      </div>

      <div class="group-title">{{ tCat('time_control') }}</div>

      <label>
        <span class="required-label">{{ tField('time_control_code') }}</span>
        <select v-model="form.time_control_code" required>
          <option value="">{{ tUI('select_placeholder') }}</option>
          <option v-for="t in lookups.time_control_types" :key="t" :value="t">{{ t }}</option>
        </select>
      </label>
      <label v-if="form.time_control_code">
        <span class="required-label">{{ tField('time_control_desc') }}</span>
        <select v-model="form.time_control_desc" required>
          <option value="">{{ tUI('select_placeholder') }}</option>
          <option v-for="opt in timeControlDescOptions" :key="opt" :value="opt">{{ opt }}</option>
          <option value="Other">Other</option>
        </select>
      </label>
      
      <!--
        One sentence instead of twelve boxes: X min/end + S sec increment or
        delay, or with the tick X min / first Y moves + X min/end + S sec.
        "X min/end" is FRS's final session; the first period, when ticked, is
        its first control, and the increment goes on both since it runs the
        whole game. Same fields as before, so the workbook and the
        dataplatform read it unchanged; the description is written in FIDE's
        own style.
      -->
      <div v-if="form.time_control_desc === 'Other'" class="tc-custom">
        <span class="required-label">{{ tField('timectl_other_desc') }}</span>
        <div class="tc-sentence">
          <template v-if="tcSecondPeriod">
            <input type="text" v-digits v-model="form.timectl1_minutes" maxlength="3" required :aria-label="tField('timectl1_minutes')">
            <span>{{ tUI('tc_min_first') }}</span>
            <input type="text" v-digits v-model="form.timectl1_moves" maxlength="3" required :aria-label="tField('timectl1_moves')">
            <span>{{ tUI('tc_moves') }} +</span>
          </template>
          <input type="text" v-digits v-model="form.timectl_final_minutes" maxlength="3" required :aria-label="tField('timectl_final_minutes')">
          <span>{{ tUI('tc_min_end') }} +</span>
          <input type="text" v-digits v-model="form.timectl_final_inc_seconds" maxlength="3" required :aria-label="tField('timectl_final_inc_seconds')">
          <span>{{ tUI('tc_sec') }}</span>
          <select v-model="form.timectl_final_inc_type" required :aria-label="tField('timectl_final_inc_type')">
            <option value="">{{ tUI('select_placeholder') }}</option>
            <option v-for="opt in lookups.inc_delay_options" :key="opt" :value="opt">{{ tOptInc(opt) }}</option>
          </select>
        </div>
        <label class="tc-second">
          <input type="checkbox" v-model="tcSecondPeriod">
          <span>{{ tUI('tc_second_period') }}</span>
        </label>
        <div v-if="form.timectl_other_desc" class="tc-preview">{{ form.timectl_other_desc }}</div>
      </div>

      <div class="group-title">{{ tCat('other_parameters') }}</div>

      <label>
        <span>{{ tField('max_rating') }}</span>
        <input type="text" v-digits v-model="form.max_rating" min="0">
        <div v-if="ratingRequirement === 'not_rateable'" style="color: #ef4444; font-size: 0.85rem; margin-top: 0.25rem; font-weight: 600;">
          {{ tUI('fide_under_60_warning') }}
        </div>
        <div v-else-if="ratingRequirement === 'require_1800'" style="color: #d97706; font-size: 0.85rem; margin-top: 0.25rem; font-weight: 500;">
          {{ tUI('fide_under_90_warning') }}
        </div>
        <div v-else-if="ratingRequirement === 'require_2400'" style="color: #d97706; font-size: 0.85rem; margin-top: 0.25rem; font-weight: 500;">
          {{ tUI('fide_under_120_warning') }}
        </div>
      </label>
      <label>
        <span>{{ tField('age_limit') }}</span>
        <select v-model="form.age_limit">
          <option v-for="opt in lookups.age_limit_options" :key="opt" :value="opt">{{ tOptAge(opt) }}</option>
        </select>
      </label>
      <label v-if="form.age_limit && form.age_limit !== 'None'">
        <span class="required-label">{{ tField('age_limit_value') }}</span><input type="text" v-digits v-model="form.age_limit_value" min="0" required>
      </label>

      <label>
        <span class="required-label">{{ tField('all_digital_clocks') }}</span>
        <select v-model="form.all_digital_clocks" required>
          <option value="">{{ tUI('select_placeholder') }}</option>
          <option v-for="opt in lookups.yes_no" :key="opt" :value="opt">{{ tOptYesNo(opt) }}</option>
        </select>
      </label>
      <label>
        <span>{{ tField('internet_tx') }}</span>
        <select v-model="form.internet_tx">
          <option value="">{{ tUI('select_placeholder') }}</option>
          <option v-for="opt in lookups.yes_no" :key="opt" :value="opt">{{ tOptYesNo(opt) }}</option>
        </select>
      </label>
      <label v-if="form.internet_tx === 'Yes'">
        <span class="required-label">{{ tField('internet_tx_boards') }}</span><input type="text" v-digits v-model="form.internet_tx_boards" min="1" required>
      </label>

      <label>
        <span class="required-label">{{ tField('tiebreak_method') }}</span>
        <select v-model="form.tiebreak_method" required>
          <option value="">{{ tUI('select_placeholder') }}</option>
          <option v-for="opt in lookups.tiebreak_options" :key="opt" :value="opt">{{ opt }}</option>
        </select>
      </label>
      <label v-if="form.tiebreak_method === 'Other'">
        <span class="required-label">{{ tField('tiebreak_other') }}</span><input type="text" v-model="form.tiebreak_other" required>
      </label>

      <label>
        <span class="required-label">{{ tField('software') }}</span>
        <select v-model="form.software" required>
          <option value="">{{ tUI('select_placeholder') }}</option>
          <option v-for="opt in lookups.software_options" :key="opt" :value="opt">{{ opt }}</option>
        </select>
      </label>
      <label v-if="form.software === 'Other'">
        <span class="required-label">{{ tField('software_other') }}</span><input type="text" v-model="form.software_other" required>
      </label>

      <label><span>{{ tField('software_version') }}</span><input type="text" v-model="form.software_version"></label>
      
      <label>
        <span>{{ tField('pgn_provided') }}</span>
        <select v-model="form.pgn_provided">
          <option value="">{{ tUI('select_placeholder') }}</option>
          <option v-for="opt in lookups.yes_no" :key="opt" :value="opt">{{ tOptYesNo(opt) }}</option>
        </select>
      </label>
      
      <label>
        <span class="required-label">{{ tField('contact_email') }}</span>
        <input type="text" v-model="form.contact_email" autocomplete="email" inputmode="email" required>
        <div style="font-size: 0.82rem; color: var(--muted); margin-top: 0.2rem; font-style: italic;">A confirmation email will be sent to this address. This is typically the email of the organising club.</div>
      </label>
      <label>
        <span>{{ tField('homepage') }}</span>
        <input type="text" v-model="form.homepage">
        <div v-if="form.homepage && !form.homepage.includes('http')" style="color:var(--error); font-size:0.85rem; margin-top:0.25rem;">
          Warning: URL should usually contain http or https.
        </div>
      </label>
      <label><span>{{ tField('prize_fund') }}</span><input type="text" v-model="form.prize_fund"></label>
      <label><span>{{ tField('remarks') }}</span><textarea v-model="form.remarks"></textarea></label>

      <label v-if="criticalReports.length" class="report-deadline-ack">
        <input type="checkbox" v-model="form.report_deadline_ack">
        <span>{{ tUI('report_deadline_ack').replace('{reports}', criticalReportsText) }}</span>
      </label>

      <div v-if="turnstileSitekey" class="turnstile-box">
        <div ref="turnstileEl"></div>
        <div v-if="turnstilePending" class="turnstile-hint">{{ tUI('turnstile_hint') }}</div>
      </div>
      <button type="submit" :disabled="waitingdialog || submitCooldown || turnstilePending">
        {{ waitingdialog ? '...' : (submitCooldown ? 'Submitted' : tUI('export_btn')) }}
      </button>
    </form>
  </div>
</template>

<style>
html {
  --bg: #ffffff;
  --text: #111827;
  --muted: #4b5563;
  --card-bg: #ffffff;
  --border: #e5e7eb;
  --accent: #2e7d32;
  --accent-dark: #1b5e20;
  --accent-soft: #e8f5e9;
  --error: #b91c1c;
  --focus-ring: #a5d6a7;
  overflow-y: auto !important;
}

body, .v-application {
  background-color: var(--bg) !important;
  color: var(--text) !important;
  margin: 0;
  padding: 0;
}
</style>

<style scoped>

.form-shell {
  font-family: system-ui, -apple-system, BlinkMacSystemFont, sans-serif;
  max-width: 900px;
  margin: 2rem auto;
  background-color: var(--card-bg, #ffffff);
  color: var(--text, #111827);
  border-radius: 0.75rem;
  border: 1px solid var(--border, #e5e7eb);
  border-left: 5px solid var(--accent-dark, #1b5e20);
  padding: 1.75rem 1.75rem 1.5rem;
  box-shadow: 0 18px 45px rgba(27, 94, 32, 0.12);
}

.shell-header {
  margin-bottom: 0.35rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}
.clear-btn {
  flex: none;
  padding: 0.35rem 1rem;
  font-size: 0.85rem;
  font-weight: 600;
  border-radius: 999px;
  border: 1px solid var(--accent, #2e7d32);
  background: transparent;
  color: var(--accent, #2e7d32);
  cursor: pointer;
}
.clear-btn:hover { background: var(--accent, #2e7d32); color: #ffffff; }
.clear-btn:focus-visible { outline: 2px solid var(--accent, #2e7d32); outline-offset: 2px; }
h1 { margin: 0; font-size: 1.35rem; letter-spacing: 0.02em; color: var(--accent, #2e7d32); }
.note { margin: 0 0 1rem; font-size: 0.9rem; color: var(--muted, #4b5563); }

.warning {
  margin: 0 0 1rem;
  padding: 0.75rem 0.9rem;
  border-radius: 0.5rem;
  border: 1px solid #f59e0b;
  background: #fffbeb;
  color: #92400e;
  font-size: 0.92rem;
}

.error { color: var(--error, #b91c1c); margin-bottom: 1rem; font-weight: 600; font-size: 0.95rem; }

form { display: grid; grid-template-columns: 1fr; gap: 0.75rem; }
label { display: block; font-size: 0.95rem; padding-left: 0; border-left: 0 solid transparent; }

label span { display: block; margin-bottom: 0.25rem; font-weight: 400; }
label span.required-label { font-weight: 700; }
input, textarea, select {
  width: 100%;
  padding: 0.4rem 0.5rem;
  font: inherit;
  box-sizing: border-box;
  border-radius: 0.375rem;
  border: 1px solid var(--border, #e5e7eb);
  background-color: var(--card-bg, #ffffff);
  color: var(--text, #111827);
}
input:focus, textarea:focus, select:focus { outline: 2px solid var(--focus-ring, #a5d6a7); outline-offset: 1px; }
.input-error { border-color: var(--error, #b91c1c) !important; }
textarea { min-height: 4rem; }
.tc-custom > .required-label { display: block; margin-bottom: 0.25rem; font-weight: 700; font-size: 0.95rem; }
.tc-sentence { display: flex; flex-wrap: wrap; align-items: center; gap: 0.4rem; }
.tc-sentence input { width: 4.5rem; text-align: right; }
.tc-sentence select { width: auto; }
.tc-sentence span { white-space: nowrap; }
.tc-second { display: flex; align-items: center; gap: 0.5rem; margin-top: 0.6rem; }
.tc-second input { width: auto; }
.tc-second span { margin: 0; }
.tc-preview { margin-top: 0.4rem; font-size: 0.85rem; color: var(--muted, #4b5563); font-family: ui-monospace, monospace; }
.group-title { margin-top: 1.5rem; font-weight: 700; font-size: 0.98rem; color: var(--muted, #4b5563); }
.turnstile-box {
  margin-top: 1rem;
}
.turnstile-hint {
  font-size: 0.82rem;
  color: var(--muted);
  font-style: italic;
  margin-top: 0.3rem;
}
button[type="submit"] {
  margin-top: 1.5rem;
  padding: 0.6rem 1.2rem;
  font-weight: 600;
  border-radius: 999px;
  border: none;
  background-color: var(--accent, #2e7d32);
  color: #ffffff;
  cursor: pointer;
}
button[type="submit"]:hover:not(:disabled) { background-color: var(--accent-dark, #1b5e20); }
button[type="submit"]:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
button[type="submit"]:focus-visible { outline: 2px solid var(--focus-ring, #a5d6a7); outline-offset: 2px; }
.hidden { display: none; }
.round-row.active { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 0.75rem; }
.round-row .report-deadline { grid-column: 1 / -1; margin-top: -0.4rem; }
.report-deadline-expected { font-size: 0.8rem; color: var(--muted, #4b5563); margin-top: 0.25rem; }
.report-deadline-warning { color: #d97706; font-size: 0.85rem; margin-top: 0.25rem; font-weight: 500; }
.report-deadline-ack {
  display: flex;
  align-items: flex-start;
  gap: 0.5rem;
  margin-top: 1rem;
  padding: 0.75rem 0.9rem;
  border-radius: 0.5rem;
  border: 1px solid #f59e0b;
  background: #fffbeb;
  color: #92400e;
}
.report-deadline-ack input { width: auto; margin-top: 0.2rem; }
.report-deadline-ack span { margin-bottom: 0; font-weight: 600; }
/* The name first, as in the workbook; the FIDE ID after it, narrow. Swapped
   round until 19 November 2026, and a club filled both the wrong way. */
.person-row { display: grid; grid-template-columns: 1fr minmax(150px, 260px); gap: 0.75rem; align-items: start; }
.organizer-dropdown {
  position: absolute;
  z-index: 20;
  top: 100%;
  left: 0;
  right: 0;
  margin: 0.15rem 0 0;
  padding: 0.25rem 0;
  list-style: none;
  background-color: var(--card-bg, #ffffff);
  border: 1px solid var(--border, #e5e7eb);
  border-radius: 0.375rem;
  box-shadow: 0 8px 20px rgba(27, 94, 32, 0.15);
  max-height: 220px;
  overflow-y: auto;
}
.organizer-dropdown li {
  padding: 0.4rem 0.6rem;
  cursor: pointer;
  font-size: 0.9rem;
}
.organizer-dropdown li:hover {
  background-color: var(--accent-soft, #e8f5e9);
}
.organizer-dropdown-meta {
  color: var(--muted, #4b5563);
  font-size: 0.8rem;
}
.organizer-searching-hint {
  color: var(--muted, #4b5563);
  font-weight: 400;
  margin-left: 0.3rem;
}
.input-with-badge {
  position: relative;
  display: flex;
  align-items: center;
}
.input-with-badge input {
  padding-right: 4.5rem;
}
.arbiter-pill {
  position: absolute;
  right: 0.5rem;
  top: 50%;
  transform: translateY(-50%);
  pointer-events: none;
  color: var(--accent-dark, #1b5e20);
  font-size: 0.78rem;
  font-weight: 700;
  background: var(--accent-soft, #e8f5e9);
  padding: 0.15rem 0.45rem;
  border-radius: 4px;
  border: 1px solid rgba(46, 125, 50, 0.25);
  line-height: 1;
}
.arbiter-pill.no-license {
  color: var(--error, #b91c1c);
  background: #fef2f2;
  border: 1px solid rgba(185, 28, 28, 0.25);
  font-size: 0.75rem;
}
.arbiter-note {
  display: block;
  margin-top: 0.25rem;
  color: var(--error, #b91c1c);
  font-size: 0.8rem;
  font-weight: 600;
}

:deep(.v-application),
:deep(.v-application__wrap) {
  min-height: auto !important;
  background: transparent !important;
}

@media (max-width: 640px) {
  .form-shell { padding: 1.25rem 1.25rem 1.1rem; }
  .round-row.active { grid-template-columns: 1fr; }
  .person-row { grid-template-columns: 1fr; }
}
</style>
