// Privacy, Terms and Disclaimer. They say what the site does today: change them when it starts to do something else.
import { report } from '../records.js';
const fix = `<a href="${report('the site', 'site').replace(/&/g, '&amp;').replace(/"/g, '&quot;')}" rel="noopener">GitHub</a>`;
const PAGES = {
  privacy: ['Privacy', `
    <h2>What we collect</h2><p>Nothing. TexAsterism has no accounts, no cookies, no ads and no visitor tracking. Your searches, filters and watchlist are not sent to us.</p>
    <h2>What stays in your browser</h2><p>Your theme, your watchlist and whether the opening has played. Clearing your browser’s data for this site removes them.</p>
    <h2>Our host</h2><p>The site is served by Vercel. Like any web host, it receives your IP address, your browser type and the files you request, and we may see those in its logs. <a href="https://vercel.com/legal/privacy-policy" rel="noopener">Vercel’s privacy policy</a> covers what it keeps.</p>
    <h2>Links out</h2><p>Sources and the correction form open other sites, which have their own policies. A correction sent through GitHub can be seen by others.</p>
    <h2>People in the records</h2><p>The records cover companies and investors and come from public sources. A record may name a person, for example when a firm is named after them. We aim never to publish personal contact details or home addresses. To have something about you corrected or removed, tell us on ${fix}.</p>`],
  terms: ['Terms', `
    <p>By using TexAsterism you accept these terms. If you don’t, please don’t use the site.</p>
    <h2>Using it</h2><p>You may browse, link to, quote and download the records for your own research. Please name TexAsterism, and check the original source before you rely on a record. The sources keep their own rights and rules.</p>
    <h2>What not to do</h2><p>Don’t break the law, harass anyone in the records, overload or attack the site, or present altered records as ours.</p>
    <h2>No promises</h2><p>The site is free and provided as it is, without warranties of any kind. It may be wrong, change or go offline without notice. Your use of it is at your own risk, and the <a href="#/disclaimer">disclaimer</a> applies.</p>
    <h2>Liability</h2><p>As far as the law allows, the people behind TexAsterism are not liable for losses that come from using the site or relying on it.</p>
    <h2>Changes</h2><p>These terms may change. The date below says when they last did.</p>`],
  disclaimer: ['Disclaimer', `
    <h2>Not advice</h2><p>TexAsterism is for information only. Nothing here is investment, legal, tax or financial advice, a recommendation, or an offer to buy or sell a security.</p>
    <h2>Not complete</h2><p>It shows what we tracked in public sources. Startups, investors and rounds are missing, and some records are out of date or wrong. A total counts only money with a known amount.</p>
    <h2>How records are made</h2><p>Software, including AI tools, helped collect, match and check the records. Each one links to its source so you can check it yourself.</p>
    <h2>Not connected</h2><p>TexAsterism is independent. It is not affiliated with or endorsed by the companies, investors, programs or agencies it lists, the SEC, or the State of Texas. Names belong to their owners. Being listed is not a judgment of quality.</p>
    <h2>Mistakes</h2><p>Found one? Tell us on ${fix}.</p>`],
};
export function render(main) {
  const k = location.hash.replace(/^#\/?/, '').split(/[/?]/)[0], [title, body] = PAGES[k];
  document.title = `${title} · TexAsterism`; main.innerHTML = `<article class="legal-page"><h1>${title}</h1>${body}<p class="when">Last changed January 1, 2027</p></article>`;
}
