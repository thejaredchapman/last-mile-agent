const paths = {
  sun: "M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5",
  snow: "M12 2v20M3 7l18 10M3 17 21 7M9 4l3 3 3-3M9 20l3-3 3 3M3 11l4-2-1-4M18 19l-1-4 4-2M3 13l4 2-1 4M18 5l-1 4 4 2",
  wind: "M3 8h9a3 3 0 1 0-3-3M2 12h17a3 3 0 1 0-3-3M4 16h10a3 3 0 1 1-3 3",
  rain: "M5 14a4 4 0 0 1 0-8 6 6 0 0 1 12 1 4 4 0 0 1 2 8M9 13l-2 6m7-6-3 9m6-5-1 4",
  storm: "M6 15a4 4 0 0 1 0-8 6 6 0 0 1 12 1 4 4 0 0 1 1 7M14 10l-5 7h5l-3 5",
  profile: "M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21v-2a8 6 0 1 1 16 0v2z",
  staff: "M12 2 3 6v5q0 7 9 11 9-4 9-11V6zM8 11l3 3 5-5",
  rent: "M4 5h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V7q0-2 2-2Z M2 10h20M6 15h4",
  maintenance: "M21 5a6 6 0 0 1-7 8L6 21a2 2 0 0 1-3-3l8-8a6 6 0 0 1 8-7l-4 4 2 2z",
  home: "M3 10l9-7 9 7v11h-6v-7H9v7H3z",
  utilities: "M9 3v5m6-5v5M6 8h12v4a6 6 0 1 1-12 0zM12 18v4",
  phone: "M4 3h4l2 5-3 2q2 5 7 7l2-3 5 2v4q-1 2-4 1A18 18 0 0 1 3 7q-1-3 1-4Z",
  mail: "M2 5h20v14H2zM2 5l10 8 10-8",
  wifi: "M2 8a16 16 0 0 1 20 0M5 12a11 11 0 0 1 14 0M8 16a6 6 0 0 1 8 0M12 20h.1",
  bin: "M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7",
  flame: "M12 2q1 6-3 10L7 8q-6 11 5 14 15-2 0-20Z",
  rights: "M12 4v17M7 21h10M3 7l9-3 9 3M5 7l-3 8h6L5 7m14 0-3 8h6l-3-8M2 15q3 5 6 0m8 0q3 5 6 0",
  tickets: "M3 5h18v5a2 2 0 0 0 0 4v5H3v-5a2 2 0 0 0 0-4z M9 5v2m0 4v2m0 4v2",
  scorecard: "M4 20V10h4v10z M10 20V4h4v16z M16 20v-7h4v7z",
  apartments: "M3 20v-9a9 9 0 0 1 18 0v6a4 4 0 0 1-4 4h-4 M3 12h4v6H3 M21 12h-4v6h4",
  menu: "M3 6h18M3 12h18M3 18h18",
  close: "M5 5l14 14M19 5 5 19",
  plumbing: "M12 2C10 6 5 10 5 15a7 7 0 0 0 14 0c0-5-5-9-7-13Z M8.5 15q0 2.5 2.5 3",
  payment: "M4 5h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V7q0-2 2-2Z M2 10h20M6 15h4",
  hvac: "M12 2v20M3 7l18 10M3 17 21 7M9 4l3 3 3-3M9 20l3-3 3 3M3 11l4-2-1-4M18 19l-1-4 4-2M3 13l4 2-1 4M18 5l-1 4 4 2",
  electrical: "M14 2 4 14h7l-1 8 10-12h-7z",
  appliance: "M4 2h16v20H4z M4 7h16 M7 4.5h1 M16 4.5h1 M17 14a5 5 0 1 1-10 0 5 5 0 0 1 10 0",
  access: "M17 11a5 5 0 1 0-5-5c0 1 .2 1.5.5 2L3 17v4h5v-3h3v-3l4-4Z M17 6h.1",
  pests:
    "M7 12a5 5 0 0 1 10 0v4a5 5 0 0 1-10 0z M9 8V6a3 3 0 0 1 6 0v2 M3 8l4 3m10 0 4-3M3 14h4m10 0h4M3 20l4-3m10 0 4 3",
  building: "M3 21h18M5 21V3h10v18M15 9h5v12M9 7h2m-2 4h2m-2 4h2",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6",
  right: "m9 6 6 6-6 6",
  left: "m15 6-6 6 6 6",
  check: "m5 12 4 4L19 6",
  message: "M5 4h14q2 0 2 2v10q0 2-2 2H9l-6 4V6q0-2 2-2zM7 9h10M7 13h6",
  route: "M4 5h11a3.5 3.5 0 0 1 0 7H9a3.5 3.5 0 0 0 0 7h11m-4-4 4 4-4 4",
  reply: "M10 5 3 12l7 7v-5c6 0 9 1 11 5 0-7-4-10-11-10Z",
  tool: "M21 5a6 6 0 0 1-7 8L6 21a2 2 0 0 1-3-3l8-8a6 6 0 0 1 8-7l-4 4 2 2z",
  sandbox: "m12 2 9 5v10l-9 5-9-5V7zM3 7l9 5 9-5M12 12v10M7.5 4.5l9 5",
  copy: "M8 8h12v13H8z M15 5V3H3v12h2",
};
export type SymbolName = keyof typeof paths;
export function Icon({ name, size = 19 }: { name: SymbolName; size?: number }) {
  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={paths[name]} />
    </svg>
  );
}

export function Neighborhood() {
  return (
    <svg className="scene" aria-hidden="true" viewBox="0 0 480 150" fill="none">
      <defs>
        <pattern id="windows" width="21" height="25" patternUnits="userSpaceOnUse">
          <path fill="#155449" d="M0 0h11v16H0z" />
          <path fill="#85cbb2" d="M0 1h9v5H0z" />
        </pattern>
        <g id="tree">
          <path fill="#388769" d="M0 0c-27 0-14-56 0-56S27 0 0 0" />
          <path d="M0 14v-49m-8 11 8 9 8-12" stroke="#10493d" strokeWidth="2.5" />
        </g>
        <g id="balcony">
          <path fill="#164d42" d="M0 0h45v21H0z" />
          <path fill="#9ed2bd" d="M3 2h17v16H3zm20 0h18v16H23z" />
          <path
            d="M-3 12h51M1 12v9m7-9v9m7-9v9m7-9v9m7-9v9m7-9v9m7-9v9"
            stroke="#10493d"
            strokeWidth="1.6"
          />
          <path d="M-3 21h51" stroke="#f9edce" strokeWidth="4" />
        </g>
      </defs>
      <circle cx="345" cy="66" r="53" fill="#ffcf66" />
      <path fill="#d5e9dc" d="M15 141q50-82 135-58T311 80q92-74 161 61" />
      <path d="M54 141V99h44V75h37v66m230 0V68h40v26h35v47" fill="#b5d9c7" />
      <path d="M105 141V65l63-19 44 17v78" fill="#f7ab79" />
      <path d="M168 46v95h44V63" fill="#ca6c4c" />
      <path d="m101 66 67-21 47 17" stroke="#144a41" strokeWidth="5" />
      <path d="M120 73h42v64h-42z" fill="url(#windows)" />
      <path d="M188 140V23l83-13 44 22v109" fill="#93ceab" />
      <path d="M271 10v131h44V32" fill="#388769" />
      <path d="M182 23 271 9l48 23" stroke="#114c3c" strokeWidth="6" />
      <path d="M204 43h58v97h-58z" fill="url(#windows)" />
      <path d="M280 35v103m13-95v95" stroke="#205f4e" strokeWidth="7" />
      <path fill="#ffe2a2" d="M248 141V66l76-15 52 17v73" />
      <path fill="#eb9861" d="M324 51v90h52V68" />
      <path d="M244 66l80-16 56 18" stroke="#174d42" strokeWidth="5" />
      <path fill="url(#windows)" d="M332 74h36v58h-36z" />
      {[73, 105].map((y) => (
        <use key={y} href="#balcony" x="263" y={y} />
      ))}
      <path
        fill="#74af72"
        d="M38 141q2-27 32-20 9-21 36 2 29-17 44 18m171 0q10-37 41-16 23-28 44-3 22-10 40 19"
      />
      <use href="#tree" x="94" y="128" />
      <use href="#tree" transform="translate(178 125) scale(1.2)" />
      <use href="#tree" transform="translate(396 124) scale(1.35)" />
      <path
        d="M26 142h436M60 148h74m171 0h91"
        stroke="#42886c"
        strokeWidth="2.5"
        strokeLinecap="round"
      />
      <path
        d="M57 51q7-2 11 5 3-7 11-6m-2-14q6-2 9 4 4-6 9-5m309 5q8-2 12 5 5-7 11-5"
        stroke="#22634f"
        strokeWidth="2.4"
        strokeLinecap="round"
      />
    </svg>
  );
}
