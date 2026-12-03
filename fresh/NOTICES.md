# Source and third-party notices

The dashboard HTML, CSS, icons and local adapter are provided as editable source in this archive. They derive from the AI OS dashboard implementation identified in SOURCE-PROVENANCE.json. This package contains no personal AI OS data or integration credentials.

`static/d3.min.js` is D3.js v7.9.0, copyright 2010–2023 Mike Bostock and contributors, distributed under the ISC license. See the upstream license at https://github.com/d3/d3/blob/main/LICENSE. The packaged file is locally bundled so the dashboard does not need a CDN.

The original font families are bundled locally: Manrope and JetBrains Mono for Classic, JetBrains Mono and Barlow Condensed for Current. Their SIL Open Font License notices and download provenance are in `static/fonts/`. No font service is contacted at runtime. Font rendering can still differ slightly by browser and operating system.
