/* Qosmi Wholesale (29/11/2026) : un pro connecté (client B2B Shopify) voit les prix HT.
   La boutique affiche ses prix TVA comprise ; le catalogue B2B « Qosmi Wholesale » contient donc prix pro HT × 1,21.
   Ce script affiche le HT (÷ 1,21) avec la mention « HT » ; la TVA est calculée au paiement (21 % en Belgique,
   autoliquidation pour un pro d'un autre pays de l'UE). Chargé seulement pour les clients B2B (layout). */
const LANG = document.documentElement.lang.toLowerCase();
const NL = LANG.startsWith('nl'), EN = LANG.startsWith('en');
const HT = NL ? 'excl. btw' : (EN ? 'excl. VAT' : 'HT');
const BANDEAU = NL
  ? '<strong>Professionele ruimte</strong> — prijzen excl. btw, minimum 200 €. Kies bij het afrekenen « later betalen »: u ontvangt de factuur, te betalen per overschrijving.'
  : EN ? '<strong>Trade area</strong> — prices excl. VAT, minimum €200. At checkout, choose « pay later »: you receive the invoice, payable by bank transfer.'
  : '<strong>Espace pro</strong> — prix HT, minimum 200 € HT. Au paiement, choisissez « moyen de paiement plus tard » : vous recevez la facture, à régler par virement.';
const ZONES = '.price, .compare-at-price, [class*="price"], [class*="total"], [class*="subtotal"], .cart-items, cart-items-component';

function versHT(texte) {
  const m = texte.match(/(\d[\d.,\s  ]*\d|\d)/);
  if (!m) return null;
  const brut = m[1].replace(/[\s  ]/g, '');
  const dernier = Math.max(brut.lastIndexOf(','), brut.lastIndexOf('.'));
  const dec = dernier >= 0 && brut.length - dernier - 1 === 2 ? brut[dernier] : null;
  const entier = dec ? brut.slice(0, dernier).replace(/[.,]/g, '') : brut.replace(/[.,]/g, '');
  const v = parseFloat(entier + (dec ? '.' + brut.slice(dernier + 1) : ''));
  if (!isFinite(v)) return null;
  const ht = (Math.round(v / 1.21 * 100) / 100).toFixed(2).replace('.', dec || ',');
  return texte.replace(m[1], ht);
}

function traiter() {
  document.querySelectorAll(ZONES).forEach((zone) => {
    zone.querySelectorAll('bdi').forEach((b) => {
      if (b.closest('price-facet-component, .price-facet')) return;  // filtre de prix : laissé tel quel
      const t = b.textContent;
      if (!/€|EUR/.test(t) || b.dataset.qkHt === t) return;
      const ht = versHT(t);
      if (!ht) return;
      b.dataset.qkHt = ht;
      b.textContent = ht;
      if (!(b.nextElementSibling && b.nextElementSibling.classList.contains('qk-ht'))) {
        const s = document.createElement('small');
        s.className = 'qk-ht';
        s.textContent = ' ' + HT;
        b.after(s);
      }
    });
  });
  if (!document.querySelector('.qk-b2b-bandeau')) {
    const d = document.createElement('div');
    d.className = 'qk-b2b-bandeau';
    d.innerHTML = BANDEAU;
    document.body.prepend(d);
  }
}

let minuteur = null;
new MutationObserver(() => { clearTimeout(minuteur); minuteur = setTimeout(traiter, 80); })
  .observe(document.body, { childList: true, subtree: true, characterData: true });
traiter();
