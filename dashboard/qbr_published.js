/* Figures of QBR reports as they were published (typed from the presented slides).
 * A quarter listed here is shown exactly as published, and the next report compares against it
 * (variation chips on the growth outlook slide, previous market figures in brackets on the EMEA slide).
 * Growth figures in % (one decimal as on the slide); null = blank on the slide.
 * Rows: res / res_new / res_reno = residential; non / non_new / non_reno = non-residential (definitions of that deck).
 * Chips: sp strongly positive, p positive, n neutral, ng negative, sn strongly negative ([’Y E, CAGR] per column). */
window.HFC_QBR_PUBLISHED = {
  "2026Q3": {
    deck: "QBR3 2026, Oxford Economics data of 27 Jun 2026",
    goSrc: "Source: Oxford Economics June 2026 release (27 Jun 2026), Group strategy and M&A analysis",
    goNotes: "Notes: (1) Single family only. (2) Commercial buildings + multifamily residential. USA and China: residential total and non-residential building total.",
    go: {
      us: { res: [-5.05, -2.32, 3.5], non: [-5.69, -0.2, 2.16] },
      de: { res: [-4.85, -0.01, 1.8], res_new: [-3.64, 7.96, 3.06], res_reno: [-5.1, -1.71, 1.52], non: [-3.34, 2.54, 3.43], non_new: [-4.97, 3.51, 3.14], non_reno: [-2.38, 1.99, 3.59] },
      fr: { res: [-0.15, 1.03, 1.67], res_new: [-6.45, -4.2, 1.12], res_reno: [1.85, 2.55, 1.83], non: [-0.55, 1.7, 1.63], non_new: [-3.63, 0.61, 0.81], non_reno: [1.33, 2.33, 2.1] },
      nl: { res: [0.6, 2.29, 2.75], res_new: [1.15, 1.99, 2.09], res_reno: [0.26, 2.48, 3.15], non: [0.75, 2.91, 2.99], non_new: [0.77, 3.43, 2.58], non_reno: [0.72, 2.22, 3.53] },
      eu: { res: [-1.66, 0.84, 2.29], res_new: [-1.17, 3.19, 3.16], res_reno: [-1.93, -0.43, 1.81], non: [-0.32, 2.5, 2.85], non_new: [-0.5, 3.81, 3.08], non_reno: [-0.15, 1.38, 2.65] },
      cn: { res: [-13.9, -12.11, 3.3], non: [1.59, 1.67, 3.85] }
    },
    // USA and China: residential total / non-residential building total (the June data has no split), so not compared in Q4
    oldDefs: ["us", "cn", "us_oe", "us_tot"],
    chips: { us: ["p", "p"], de: ["ng", "p"], fr: ["p", "p"], nl: ["p", "p"], eu: ["n", "p"], cn: ["ng", "n"] },
    dodge: { dodge_total: [null, 2.1, null], dodge_res: [null, null, null], dodge_non: [null, 2.8, null] },
    banner: "Global positive outlook for Europe, USA non-residential outlook boosted amid strong data centre activity, China res. under pressure",
    // EMEA: market 2025 and 2026 forecast (residential¹ + commercial², Oxford Economics levels of 27 Jun 2026);
    // m1Deck / a1Deck = 2025 market and arrow as presented in the Q3 deck, shown as is (static, no brackets) on the next report;
    // m2Deck = 2026 market forecast as presented in the Q3 deck, shown in brackets on the next report
    em: {
      Germany: { m1Deck: -3.6, a1Deck: "down", m2Deck: 1.3, m1: -4.05, m2: 1.34, a1: "down", a2: "up" },
      France: { m1Deck: -0.4, a1Deck: "flat", m2Deck: 1.3, m1: -0.41, m2: 1.47, a1: "flat", a2: "up" },
      Netherlands: { m1Deck: 0.7, a1Deck: "up", m2Deck: 2.6, m1: 0.67, m2: 2.58, a1: "up", a2: "up" },
      "United Kingdom": { m1Deck: 0.8, a1Deck: "up", m2Deck: 1.8, m1: -1.32, m2: 0.63, a1: "down", a2: "up" },
      Belgium: { m1Deck: 0.8, a1Deck: "up", m2Deck: 0.5, m1: -0.28, m2: -0.4, a1: "flat", a2: "flat" },
      Poland: { m1Deck: 1.1, a1Deck: "up", m2Deck: 6.1, m1: -1.51, m2: 5.42, a1: "down", a2: "up" },
      Nordics: { m1Deck: 1.7, a1Deck: "down", m1DeckApprox: true, m2Deck: 1.2, m2DeckApprox: true, m1: -2.52, m2: 1.52, a1: "down", a2: "up" }
    },
    comments: {
      Germany: "Heating equipment rebounding strongly (+16.7% Q1’26), led by heat pumps (+34.7%), supporting hydronic demand",
      France: "Heating equipment remains under pressure (-18.6% Q1’26); boilers decline sharply while air/air heat pumps recover (+6.5%)",
      Netherlands: "Heating equipment remains soft (-7.2% Q1’26), despite continued heat-pump growth (+18.6%)",
      "United Kingdom": "Heating market grew +2.1% in 2025, with heat pumps significantly outperforming (+23.3%)",
      Belgium: "Heating equipment weakened (-9.0% Q1’26), while heat pumps remain resilient (+6.5%)",
      Poland: "Heating equipment stabilising (+0.1% Q1’26), with strong heat-pump momentum (+21.0%)",
      Nordics: ""
    },
    takeaways: [
      "Market turning positive: 2026 outlook improving across most key European markets",
      "Performance remains uneven: HFC growth concentrated in France, Poland and Nordics, while Netherlands and UK materially underperform",
      "Execution matters as much as market: delivery issues in H1 and HIU exposure have constrained conversion of market recovery into sales",
      "Structural shift accelerating: strong move from boilers towards heat pumps / air-to-air / VRV, reshaping product and channel demand"
    ],
    // macroeconomic indicators | building: 2026 growth and 2026-2030 CAGR (%, ":5y" ids). Oxford Economics rows from the levels of 27 Jun 2026,
    // Europe = 19 Euroconstruct countries; USA rows on totals (no split, no civil in the June data); us_val = Dodge non-res as on the growth slide
    macro: { eu_tot: 1.87, eu_new: 3.18, eu_reno: 0.82, eu_res: 0.84, eu_non: 2.5, us_oe: -0.2, us_val: 2.8,
      "eu_tot:5y": 2.68, "eu_new:5y": 2.73, "eu_reno:5y": 2.64, "eu_res:5y": 2.66, "eu_non:5y": 2.94, "us_oe:5y": 2.76, "us_val:5y": null, us_tot: -1.35, "us_tot:5y": 3.99, us_dtot: 2.1, "us_dtot:5y": null,
      oeDate: "2026-06-27", dodgeDate: null, oldDefs: ["us_oe", "us_tot"],
      defsNote: "¹ Residential = single family; ² Commercial = commercial buildings + multifamily (USA OE: residential / non-residential totals)" },
    priority: "restore execution while aligning portfolio and commercial focus with the fastest-growing technologies and markets",
    emSrc: "Source: Oxford Economics, June 2026 release (27 Jun 2026), construction work done (residential¹ + commercial²). External cross-checks: ING Research, ABN AMRO, Experian / UK Government, FFB",
    emNotes: "Note: 1_ including Comap 2_excluding Comap"
  }
};

/* Q4 2026 comments: EHI Q2 2026 (heating equipment, y/y), Oxford Economics 8 Oct vs. 27 Jun 2026, Dodge 2Q2026;
 * US context: NAHB / Census housing starts 2026, ConstructConnect and Dodge data-centre reports 2026, EHPA / IEA heat pumps 2026.
 * Built-in figures for cells that are otherwise entered on the page (yellow), per report quarter.
 * EHI heat pumps, Europe total: EHI Europe market statistics Q2 2026 (presented 31 Aug 2026; the briefing itself is not stored in the repository),
 * "8 countries total" BE, FR, DE, IT, NL, PL, ES, UK: heat pumps total +24.2% (270,800 units); Spain not included yet.
 * Euroconstruct, 19 countries: 101st EUROCONSTRUCT summary tables (June 2026), 2026 vs. 2025 in real terms: total construction
 * output +2.0%, residential +1.9%, non-residential +1.3%; forecasts reach 2028, so the multi-year column holds the 2026-2028
 * CAGR (+2.1%, +2.4%, +1.5%), marked ³ and footnoted. Tables not stored here.
 * Latest EHI and Euroconstruct releases for both reports until newer ones are out. */
window.HFC_QBR_INPUTS = {
  "2026Q3": { "mi:ec_tot": "+2.0%", "mi:ec_tot:5y": "+2.1%³", "mi:ec_res": "+1.9%", "mi:ec_res:5y": "+2.4%³", "mi:ec_non": "+1.3%", "mi:ec_non:5y": "+1.5%³", "mi:ecNote": "; ³ EC: CAGR ’26-’28", "mi:ecSrc": "Euroconstruct (Jun-’26)", "mi:hp": "+24.2%", "mi:hp:period": "Q2-’26", "mi:hp:5y": "n/a", "mi:ehiSrc": "heat pumps Q2-’26 vs. Q2-’25 excl. ES (Aug-’26)" },
  "2026Q4": { "mi:cm:1": "Europe: stable outlook (+2.0%, in line with EC), but residential¹ stalls (0.0% vs. +0.8% last QBR)", "mi:cm:2": "USA: mixed picture. Residential worsening (OE -6.2% vs. -2.3%), single-family starts at lowest since 2022. Commercial project value booming (Dodge +13.7%) on data centres and power, but work done still down (OE -0.2%): data centres remain a small share of commercial work done while offices, retail, hotels and warehouses contract", "mi:cm:3": "Heat pumps accelerating: EHI +34.5% Q3’26 (FR +55%, BE +52%, NL +40%; DE not yet available) while gas boilers fall (-8.0%)", "mi:cm:4": "", "cm:Germany": "EHI Q3’26 not yet available; Q2’26: heating equip. +22.4%, heat pumps +43.2%", "cm:France": "Heating equip. +1.6% Q3’26: boilers -21.1%, heat pumps +55.0%", "cm:Netherlands": "Heating equip. +0.6% Q3’26: boilers -12.6%, heat pumps +40.4%", "cm:United Kingdom": "Heating equip. flat (0.0% Q3’26), heat pumps +23.2%", "cm:Belgium": "Heating equip. -32.9% Q3’26: boilers -45.8%, heat pumps +52.3%", "cm:Poland": "Heating equip. +16.7% Q3’26: boilers +15.5%, heat pumps +21.6%", "cm:Nordics": "", "kt:1": "Recovery flattening: 2026 market outlook trimmed vs. last QBR in most countries", "kt:2": "Heating market mixed in Q3’26: Poland (+16.7%) grows, France and Netherlands stabilise, Belgium drops sharply (-32.9%)", "kt:3": "Shift to heat pumps accelerating (+34.5% Q3’26, 7 countries excl. DE) while gas boilers fall (-8.0%), supported by higher gas prices", "kt:4": "", "kt:priority": "restore execution while aligning portfolio and commercial focus with the fastest-growing technologies and markets (heat pumps, Germany and Poland) and protecting share in declining or flattening markets (FR, UK, NL)",
    "val:mi:us_oe": -0.2, "chip:mi:us_oe": "ng", "mi:ec_tot": "+2.0%", "mi:ec_tot:5y": "+2.1%³", "mi:ec_res": "+1.9%", "mi:ec_res:5y": "+2.4%³", "mi:ec_non": "+1.3%", "mi:ec_non:5y": "+1.5%³", "mi:ecNote": "; ³ EC: CAGR ’26-’28", "mi:ecSrc": "Euroconstruct (Jun-’26)", "mi:hp": "+34.5%", "mi:hp:period": "Q3-’26", "mi:hp:5y": "n/a", "mi:ehiSrc": "heat pumps Q3-’26 vs. Q3-’25, 7 countries excl. DE (Nov-’26)" }
};

/* Euroconstruct and EHI figures behind the slide (sheets "EC data" and "EHI data" of the Excel data bridge), per report quarter.
 * Only the summary figures are kept (the Euroconstruct dataset and the EHI briefing are licensed / members-only and not stored):
 * Euroconstruct: 19 countries aggregate, % change in real terms, from the 101st conference tables (June 2026);
 * EHI: Europe market statistics, % change vs. the same quarter of 2025 and pieces sold: Q2 2026 (Q3 report), Q3 2026 (Q4 report). */
window.HFC_EXT_DATA = {
  ec: {
    quarters: ["2026Q3", "2026Q4"],
    release: "101st EUROCONSTRUCT conference, summary tables (June 2026)",
    geo: "Euroconstruct countries (19)", unit: "% change in real terms", years: [2024, 2025, 2026, 2027, 2028],
    rows: [
      ["Residential output, new", [-8.826, 0.02, 4.321, 4.71, 4.559]],
      ["Residential output, renovation", [-1.041, -2.14, 0.456, 0.579, 1.29]],
      ["Residential output, total", [-4.122, -1.327, 1.93, 2.192, 2.598], "ec_res"],
      ["Non-residential output, new", [-2.882, -0.674, 1.444, 2.537, 1.579]],
      ["Non-residential output, renovation", [2.097, 1.104, 1.092, 1.232, 0.855]],
      ["Non-residential output, total", [-0.426, 0.226, 1.265, 1.872, 1.213], "ec_non"],
      ["Building construction output, new", [-6.241, -0.293, 3.03, 3.75, 3.258]],
      ["Building construction output, renovation", [-0.008, -1.05, 0.674, 0.804, 1.139]],
      ["Building construction output, total", [-2.734, -0.731, 1.672, 2.068, 2.064]],
      ["Civil engineering output, new", [0.814, 3.847, 3.8, 2.956, 1.985]],
      ["Civil engineering output, renovation", [3.874, 3.353, 2.696, 2.103, 0.929]],
      ["Civil engineering output, total", [2.12, 3.633, 3.322, 2.589, 1.533]],
      ["Total construction output", [-1.718, 0.219, 2.043, 2.187, 1.942], "ec_tot"]
    ]
  },
  ehi: [{
    quarters: ["2026Q3"],
    release: "EHI Europe market statistics Q2 2026 (briefing of 31 Aug 2026)", period: "Q2 2026 vs. Q2 2025",
    // country, total market % / pieces, gas condensing % / pieces, heat pumps total % / pieces, note
    rows: [
      ["Belgium", -2.5, 51200, -7.3, 38300, 47.5, 11800, ""],
      ["France", -6.9, 123200, -21.1, 60700, 18.0, 51200, ""],
      ["Germany", 22.4, 183000, -1.0, 48000, 43.2, 111000, ""],
      ["Italy", 5.5, 171500, 2.8, 141400, 29.2, 20800, ""],
      ["Netherlands", -5.0, 119000, -17.5, 76700, 38.4, 30300, "heat pumps: estimate"],
      ["Poland", 16.6, 70100, 14.3, 48900, 22.6, 19000, ""],
      ["Spain", -2.7, 57300, -2.7, 56800, null, null, "heat pumps: not available yet"],
      ["United Kingdom", -0.5, 298000, -1.6, 253100, 6.4, 26700, "heat pumps: estimate"],
      ["8 countries total", 2.8, 1073300, -4.2, 723900, 24.2, 270800, "heat pumps excl. Spain", "hp"]
    ]
  }, {
    quarters: ["2026Q4"],
    release: "EHI Europe market statistics Q3 2026 (briefing of 25 Nov 2026)", period: "Q3 2026 vs. Q3 2025",
    rows: [
      ["Belgium", -32.9, 32200, -45.8, 21400, 52.3, 9900, ""],
      ["France", 1.6, 117900, -21.1, 53500, 55.0, 55500, ""],
      ["Germany", null, null, null, null, null, null, "not available yet"],
      ["Italy", -14.2, 164400, -17.5, 141100, 28.3, 17700, ""],
      ["Netherlands", 0.6, 117800, -12.6, 76500, 40.4, 29900, "heat pumps: estimate"],
      ["Poland", 16.7, 90900, 15.5, 65700, 21.6, 22500, ""],
      ["Spain", 11.5, 66800, 13.3, 54500, 4.4, 11900, ""],
      ["United Kingdom", 0.0, 349900, -1.3, 300100, 23.2, 33400, "heat pumps: estimate"],
      ["7 countries total", -2.1, 939900, -8.0, 712800, 34.5, 180800, "excl. Germany (not available yet)", "hp"]
    ]
  }]
};

/* Verticals slides ("focus on the key verticals with one Aalberts offering | EMEA / US"), typed from the QBR deck.
 * Per row: vertical, product line, market forecast (growth of the year), source, initiative, customer, financial targets.
 * "\n" = line break in the cell. Customer logos of the US deck are written as names. Figures stay editable on the page. */
(function () {
  const rows = {
    emea: [
      ["Healthcare", "Flamco, Sentinel, UWS", "+3%", "Euroconstruct", "Appoint a Vertical Leader asap. Drive locally pro-actively by project sales & specification team", "NHS, Quironsalud, Ramsay Health Care, BAM", "1.5m EUR\n+20% sales increase"],
      ["Data Centres", "Flamco, Sentinel, UWS", "+20%", "CBRE", "Support Central DC Team locally by EMEA teams, reactively\nCooling the future + Aalberts brochure", "Evinox, AWS, Mercury, Buro Happold", "4.1m EUR\n+30% sales increase"],
      ["Hospitality", "Flamco, Sentinel, UWS", "+15%", "Lodging Econometrics", "Appoint a Vertical Leader asap. Drive locally pro-actively by project sales & specification team", "NH group, Marriott, REVO group", "TBD"],
      ["Retail", "Flamco, Sentinel, UWS", "+0.5%", "Euroconstruct", "Appoint a Vertical Leader asap. Drive locally pro-actively in D/F/CEE as a priority", "Aldi, Lidl, Carrefour, Tesco", "1.5m EUR"],
      ["DHC", "Flamco, Sentinel, UWS", "+0.5%", "Euroconstruct", "Drive locally (in D/F/CEE/Nordics) by specialist specification and engineering teams together with competence centre in Poland", "Stadtwerke Chemnitz, Stadtwerke Dresden, Dalkia, Engie, HVC", "6m EUR"]
    ],
    us: [
      ["Healthcare", "Nexus & Flamco", "+6.2%", "AIA", "Develop Flamco in the market\nImprove Rep network\nMarketing campaign", "IU Health, Community Health Network, Warren General", "8.0M\n15% org. growth\n15% sales increase"],
      ["Data Centres", "Nexus & Flamco", "+32%", "Dodge", "Connect with key engineers and owners\nFocus Rep network\nNew products / technologies\nIndustry specific trade shows / marketing", "QTS, Aligned, Vantage, Google", "17M\n580% org. growth & sales increase"],
      ["Hospitality", "Nexus & Flamco", "+6%", "AIA", "Test use case with Marriott (white paper)\nDevelop Hilton connection / account\nImprove Rep network\nConfirm opportunity to package", "Hollywood Casino Amphitheatre, Marriott, Hilton", "5.0M\n15% org. growth\n15% sales increase"],
      ["Education", "Nexus & Flamco", "+3 - 4%", "AIA", "Partner for case studies (Vacumat)\nImprove Rep network\nConfirm opportunity to package", "University of South Florida, Texas A&M University, Brown University", "10.0M\n10% org. growth\n10% sales increase"],
      ["Government", "Nexus & Flamco", "+2%", "AIA", "Local production / Buy America\nLeverage Rep network in key areas (DC)", "NIH, VA, NY Power Authority", "5.0M\n10% org. growth\n10% sales increase"]
    ]
  };
  const foot = {
    emea: "Sources: EUROCONSTRUCT Summer 2026; Oxford Economics; CBRE European Data Centres Outlook 2026; Lodging Econometrics Europe 2026. Market growth based on construction output and sector development indicators.",
    us: "Source: AIA Consensus Construction Forecast, July 2026; Dodge Construction Forecast. 2026 forecast vs. 2025, US construction spending. Please note all financial numbers here are in USD."
  };
  const keys = ["vert", "prod", "mkt", "src", "init", "cust", "tgt"], vt = {};
  Object.entries(rows).forEach(([reg, rr]) => {
    rr.forEach((row, i) => row.forEach((v, k) => { vt[`vt:${reg}:${i + 1}:${keys[k]}`] = v; }));
    vt[`vt:${reg}:foot`] = foot[reg];
  });
  ["2026Q3", "2026Q4"].forEach(q => Object.assign(window.HFC_QBR_INPUTS[q], vt));
})();

/* Q4 2026, EMEA Hospitality: Lodging Econometrics, Europe hotel construction pipeline at Q3 2026 close (Nov 2026):
 * 1,765 projects / 260,385 rooms, +6% year-over-year by projects and by rooms (Q3 2025: 1,666 projects / 245,705 rooms).
 * "vt:<reg>:<r>:mkt:fixed" = this figure is used instead of the Oxford Economics building-type series. */
Object.assign(window.HFC_QBR_INPUTS["2026Q4"], {
  "vt:emea:3:mkt": "+6%",
  "vt:emea:3:mkt:fixed": "Lodging Econometrics",
  "vt:emea:3:src": "Lodging Econometrics, Europe hotel construction pipeline (rooms, Q3-’26 vs. Q3-’25, Nov-’26)"
});

/* Q4 2026, US Education and Government: the previous estimate (in brackets, and the trend arrow) is Dodge's own forecast of the
 * 4Q2025 release instead of the AIA figure of the Q3 deck, so both figures come from the same source.
 * "vt:<reg>:<r>:mkt:prev" = id of the Dodge release the previous estimate is computed from. */
Object.assign(window.HFC_QBR_INPUTS["2026Q4"], {
  "vt:us:4:mkt:prev": "dodge-2025Q4",
  "vt:us:5:mkt:prev": "dodge-2025Q4"
});
