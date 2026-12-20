<template>
  <span class="bunFold" aria-hidden="true">
    <span>
      <svg viewBox="0 0 96 72">
        <path class="dough" d="M17 37Q8 38 8 50T17 63H78Q87 62 87 50T78 37Z"/>
        <ellipse cx="77" cy="50" rx="10" ry="13"/>
        <path d="M77 37c-10 4-8 22 0 22 9 0 8-18 0-17-6 1-5 13 0 12 4 0 3-7 0-7M10 55Q33 52 67 55"/>
        <path class="action" d="M77 28C71 4 27 3 19 28M16 17l3 11 11-4"/>
      </svg>
      Сложите
    </span>
    <span>
      <svg viewBox="0 0 96 72">
        <path class="dough" d="M32 56C26 36 28 9 46 8 66 6 71 33 64 56Q48 62 32 56Z"/>
        <path d="M34 54Q46 43 62 54M48 54V41M35 37Q35 18 42 17M61 36Q60 18 53 17"/>
        <path class="action" d="M48 3V43" stroke-dasharray="4 4"/>
        <path class="action" d="M43 36l5 8 5-8M73 46h6v12h-6"/>
        <text x="49" y="69" fill="currentColor" stroke="none" text-anchor="middle" font-size="10">1 см</text>
      </svg>
      Надрежьте
    </span>
    <span>
      <svg viewBox="0 0 96 72">
        <path class="dough" d="M48 66C36 53 10 47 10 28 10 9 34 8 48 27 62 8 86 9 86 28 86 47 60 53 48 66Z"/>
        <path id="leftCurl" d="M48 63C45 47 11 40 17 24 22 10 44 24 43 37 42 45 21 36 24 27 27 22 37 28 36 34L30 31"/>
        <use href="#leftCurl" transform="translate(96) scale(-1 1)"/>
        <path class="action" d="M41 14Q27 3 12 9M18 3l-6 6 8 2M55 14Q69 3 84 9M78 3l6 6-8 2"/>
      </svg>
      Раскройте
    </span>
  </span>
</template>
<style scoped>
.bunFold{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:5%;padding:14px 12px;border-radius:16px;background:#f6f1e5;margin-top:14px;max-width:480px}
.bunFold>span{text-align:center;font-size:clamp(11px,1.3vw,14px);font-weight:700}
.bunFold svg{display:block;width:100%;height:auto;max-height:88px;margin:0 auto 4px;stroke:#90511c;stroke-linecap:round;stroke-linejoin:round;fill:none}
.dough{fill:#ffdf9e}
.action{stroke:var(--green);stroke-width:2.4}
@media print{.bunFold{display:none}}
</style>
