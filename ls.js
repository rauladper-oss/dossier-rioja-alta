// Almacenamiento propio de la app de Rioja Alta: comparte dominio con la de Arnedo, así que todo va con prefijo "ra:"
const LSP = (() => { const P = "ra:", own = () => { const a = []; for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i); if (k && k.startsWith(P)) a.push(k.slice(P.length)); } return a; };
  return { getItem: k => localStorage.getItem(P + k), setItem: (k, v) => localStorage.setItem(P + k, v), removeItem: k => localStorage.removeItem(P + k),
    key: i => own()[i] ?? null, get length() { return own().length; } }; })();
