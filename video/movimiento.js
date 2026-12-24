// Las cuentas del movimiento: curvas, muelle y cámara. Todo son funciones puras del
// tiempo, así que cualquier fotograma se puede calcular suelto y en cualquier orden.
const clamp = (v, min = 0, max = 1) => Math.min(max, Math.max(min, v));
const lerp = (a, b, k) => a + (b - a) * k;
// Qué parte del tramo t0–t1 ha pasado ya, de 0 a 1
const seg = (t, t0, t1) => clamp((t - t0) / (t1 - t0));

// --- curvas: entra 0–1, sale 0–1 ---
const salir = n => u => 1 - (1 - u) ** n;
const entrarYSalir = entrar => u => u < .5 ? entrar(2 * u) / 2 : 1 - entrar(2 - 2 * u) / 2;
const expo = u => (2 ** (10 * u) - 1) / 1023;
const REBASE = 1.70158;   // cuánto se pasa backOut antes de volver: un 10 %
const ease = {
  cubicOut: salir(3), quartOut: salir(4), quintOut: salir(5),
  cubicInOut: entrarYSalir(u => u ** 3), quintInOut: entrarYSalir(u => u ** 5),
  expoIn: expo, expoInOut: entrarYSalir(expo),
  backOut: u => 1 - (1 - u) ** 2 * ((REBASE + 1) * (1 - u) - REBASE),
};

// Muelle amortiguado que va de 0 a 1: amortiguación < 1 (rebota) y pulsación en rad/s
function muelle(t, amortiguacion, pulsacion){
  if (t <= 0) return 0;
  const caida = amortiguacion * pulsacion, giro = Math.sqrt(pulsacion ** 2 - caida ** 2);
  return 1 - Math.exp(-caida * t) * (Math.cos(giro * t) + caida / giro * Math.sin(giro * t));
}
// Un botón pulsado en t0: se hunde y vibra un instante. Devuelve su escala
const pulsar = (t, t0) => t <= t0 ? 1 : 1 - .16 * Math.exp(-10 * (t - t0)) * Math.sin(30 * (t - t0));

// --- cámara sobre un lienzo de 1920 × 1080 ---
// Claves { t, x, y, zoom, curve }: el punto que queda en el centro y cuánto se acerca.
// El zoom se interpola en logaritmo para que acercarse y alejarse se sientan igual.
function camara(t, claves){
  const i = claves.findIndex(c => c.t >= t);
  if (i === 0) return claves[0];
  if (i < 0) return claves.at(-1);
  const a = claves[i - 1], b = claves[i], k = (b.curve ?? ease.cubicInOut)(seg(t, a.t, b.t));
  return { x: lerp(a.x, b.x, k), y: lerp(a.y, b.y, k), zoom: a.zoom * (b.zoom / a.zoom) ** k };
}
// La cámara como matriz de CSS, y el paso de un punto o una caja a la pantalla y al revés
const matriz = c => [c.zoom, 0, 0, c.zoom, 960 - c.zoom * c.x, 540 - c.zoom * c.y];
const aPantalla = (m, x, y) => [m[0] * x + m[4], m[3] * y + m[5]];
const aLienzo = (m, x, y) => [(x - m[4]) / m[0], (y - m[5]) / m[3]];
const cajaEnPantalla = (m, c) => {
  const [x, y] = aPantalla(m, c.x, c.y);
  return { x, y, w: c.w * m[0], h: c.h * m[3] };
};
// Cuántos píxeles se mueve la esquina que más se mueve entre dos posiciones de cámara
function recorrido(a, b){
  const ma = matriz(a), mb = matriz(b);
  return Math.max(...[[0, 0], [1920, 0], [0, 1080], [1920, 1080]].map(([x, y]) => {
    const [px, py] = aPantalla(mb, ...aLienzo(ma, x, y));
    return Math.hypot(px - x, py - y);
  }));
}
