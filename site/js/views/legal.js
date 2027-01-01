// Privacy policy, terms of service and disclaimer. They say what the site does today: change them when it starts to do something else.
const UPDATED = 'January 1, 2027', MAIL = 'keith.loboprabhu@duke.edu', mail = `<a href="mailto:${MAIL}">${MAIL}</a>`, out = (u, t) => `<a href="${u}" rel="noopener">${t}</a>`;
const list = a => `<ul>${a.map(x => `<li>${x}</li>`).join('')}</ul>`, p = (...a) => a.map(x => `<p>${x}</p>`).join('');
const PAGES = {
  privacy: ['Privacy Policy', 'This policy explains what information TexAsterism (“we”, “us”) handles when you visit this site, and what we do with it.', [
    ['Information we collect', p('We don’t ask for personal information to use the site. There are no accounts, no cookies, no ads and no analytics or tracking tools. Your searches, filters and watchlist are not sent to us.')],
    ['Information stored in your browser', p('The site saves a few settings on your own device so that it works the way you left it:') + list(['your light or dark theme', 'the startups and investors on your watchlist', 'whether the opening animation has played']) + p('You can remove these at any time by clearing this site’s data in your browser.')],
    ['Hosting and server logs', p(`The site is hosted by Vercel. Like any web host, Vercel receives your IP address, your browser type and the files you request, and we may see those in its logs. ${out('https://vercel.com/legal/privacy-notice', 'Vercel’s privacy notice')} explains how it handles them.`)],
    ['When you contact us', p('If you email us, we receive your address and your message. We use them to reply and to handle your request, and for nothing else.')],
    ['How we share information', p('We don’t sell your personal information or share it for advertising. We may disclose information if the law requires it.')],
    ['Links to other sites', p('Records link to their sources, and some links open GitHub. Those sites have their own privacy policies. Anything you post on GitHub can be seen by others.')],
    ['People named in the records', p(`TexAsterism publishes business information from public sources. A record may name a person, for example when a firm is named after them. We aim never to publish personal contact details or home addresses. To ask for something about you to be corrected or removed, email ${mail}.`)],
    ['Children', p('The site is not directed at children under 13, and we don’t knowingly collect information from them.')],
    ['Changes to this policy', p('If this policy changes, we will post the new version here and change the date at the top.')],
    ['Contact', p(`Questions about privacy? Email ${mail}.`)]]],
  terms: ['Terms of Service', 'These terms apply when you use TexAsterism (“we”, “us”, “the site”). Please read them along with our <a href="#/privacy">Privacy Policy</a> and <a href="#/disclaimer">Disclaimer</a>.', [
    ['Agreement to these terms', p('By using the site, you agree to these terms. If you don’t agree, please don’t use the site.')],
    ['The service', p('TexAsterism is a free site that organizes public information about Texas startups, their investors and their funding. We may change, pause or end it at any time.')],
    ['What you may do', p('You may browse, link to, quote and download the records for your own research and reporting. Please credit TexAsterism, and check the original source before you rely on a record.')],
    ['What you may not do', p('You agree not to:') + list(['break the law or violate anyone’s rights', 'use the records to harass people or send them spam', 'overload, attack or try to gain unauthorized access to the site', 'present altered records as ours, or suggest that we endorse you'])],
    ['Ownership', p('The TexAsterism name, logo, design and text belong to us unless a license says otherwise. The underlying records come from other sources, which keep their own rights and terms. Company and investor names belong to their owners.')],
    ['Other sites', p('The site links to pages we don’t control. We aren’t responsible for what they say or do.')],
    ['No warranty', p('The site is provided “as is” and “as available”, without warranties of any kind, express or implied. We don’t promise that it is accurate, complete, current or always online.')],
    ['Limitation of liability', p('To the extent the law allows, we are not liable for any loss or damage that comes from using the site, being unable to use it, or relying on its contents.')],
    ['Changes to these terms', p('We may update these terms. The date at the top shows when they last changed. If you keep using the site after that, you accept the new version.')],
    ['Contact', p(`Questions about these terms? Email ${mail}.`)]]],
  disclaimer: ['Disclaimer', 'The information on TexAsterism is provided for general information only.', [
    ['Not financial or legal advice', p('Nothing on this site is investment, financial, legal or tax advice, a recommendation, or an offer to buy or sell a security. Talk to a qualified professional before you make a decision.')],
    ['Accuracy and completeness', p('The site shows what we tracked in public sources. Startups, investors and rounds are missing, and some records are out of date or wrong. Totals count only money with a known amount.')],
    ['How the records are made', p('Software, including AI tools, helped collect, match and check the records. Each record links to its source so that you can check it yourself.')],
    ['No affiliation or endorsement', p('TexAsterism is independent. It is not affiliated with, sponsored by or endorsed by the companies, investors, programs or agencies it lists, the U.S. Securities and Exchange Commission, or the State of Texas. Being listed is not a judgment of quality.')],
    ['Corrections', p(`Found a mistake? Email ${mail} with a link to the record and, if you can, a source.`)]]],
};
export function render(main) {
  const k = location.hash.replace(/^#\/?/, '').split(/[/?]/)[0], [title, lead, sections] = PAGES[k]; document.title = `${title} · TexAsterism`;
  main.innerHTML = `<article class="legal-page"><header><h1>${title}</h1><p class="when">Last updated ${UPDATED}</p>
    <nav aria-label="Legal pages">${Object.entries(PAGES).map(([id, [t]]) => `<a href="#/${id}" ${id === k ? 'aria-current="page"' : ''}>${t}</a>`).join('')}</nav></header>
    <p class="lead">${lead}</p>${sections.map(([h, body], i) => `<section><h2>${i + 1}. ${h}</h2>${body}</section>`).join('')}</article>`;
}
