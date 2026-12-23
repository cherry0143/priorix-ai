import { motion, useMotionValue, useReducedMotion, useSpring, useTransform, type MotionValue } from "motion/react";
import { useEffect, useRef } from "react";

/** watching: eyes follow the pointer. reading: they follow the typed address. hiding: flaps fold over the eyes. away: the password is visible, so they look elsewhere. */
export type Mood = "watching" | "reading" | "hiding" | "away" | "error" | "success";
interface Shape { name: string; x: number; w: number; h: number; body: string; pocket: string; flap: string; inside: string; blink: number; eye: number }

// One envelope for each priority level, back row first. The stage is always dark, so these colours are fixed.
const FAMILY: Shape[] = [
  { name: "critical", x: 104, w: 176, h: 286, body: "#e5383b", pocket: "#f05a5c", flap: "#c9282b", inside: "#8f1a1d", blink: 4.1, eye: 13 },
  { name: "medium", x: 296, w: 150, h: 232, body: "#f5c02c", pocket: "#fbd363", flap: "#dfa511", inside: "#a87606", blink: 5.3, eye: 12 },
  { name: "high", x: 14, w: 196, h: 138, body: "#f57a24", pocket: "#fb9850", flap: "#dc6310", inside: "#a34507", blink: 3.7, eye: 12 },
  { name: "low", x: 378, w: 172, h: 122, body: "#10b981", pocket: "#3fd3a0", flap: "#0b9a6b", inside: "#066346", blink: 4.7, eye: 11 },
];
const FLOOR = 430, WIDTH = 560;
const LETTERS = [{ x: 60, y: 70, r: -14, s: 1, t: 7 }, { x: 236, y: 28, r: 9, s: 0.75, t: 9 }, { x: 452, y: 82, r: 16, s: 1.1, t: 8 }, { x: 520, y: 210, r: -10, s: 0.7, t: 10 }];
const BURST = Array.from({ length: 14 }, (_, i) => ({ x: (i - 6.5) * 46, y: -250 - ((i * 53) % 130), r: (i * 97) % 360, fill: FAMILY[i % 4]!.pocket }));
const clamp = (v: number, limit: number) => Math.max(-limit, Math.min(limit, v));
const MOUTH = { calm: "M-9 0Q0 7 9 0", glad: "M-13 -2Q0 17 13 -2", sad: "M-10 6Q0 -6 10 6", small: "M-4 2Q0 4 4 2" };

function Envelope({ shape, index, mood, shakes, px, py, still }: { shape: Shape; index: number; mood: Mood; shakes: number; px: MotionValue<number>; py: MotionValue<number>; still: boolean }) {
  const { x, w, h, body, pocket, flap, inside, eye } = shape, top = FLOOR - h, cx = x + w / 2, eyeY = Math.min(h * 0.36, 60), fold = eyeY + eye + 30, gap = w * 0.17;
  const flapPath = `M14 6L${w / 2 - 14} ${fold - 9}Q${w / 2} ${fold} ${w / 2 + 14} ${fold - 9}L${w - 14} 6Z`;
  const lookX = useTransform(px, (v) => clamp((v - cx) / 26, eye * 0.46)), lookY = useTransform(py, (v) => clamp((v - top - eyeY) / 26, eye * 0.46));
  const lean = useTransform(px, (v) => clamp((v - cx) / -70, 5 + h / 90)), faceX = useTransform(px, (v) => clamp((v - cx) / 45, w * 0.06));
  const peeking = mood === "away" && shape.name === "medium";
  const mouth = mood === "success" ? MOUTH.glad : mood === "error" ? MOUTH.sad : mood === "hiding" || mood === "away" ? MOUTH.small : MOUTH.calm;
  return (
    <motion.g initial={{ y: h + 120 }} animate={{ y: 0 }} transition={{ type: "spring", stiffness: 130, damping: 15, delay: 0.12 + index * 0.09 }}>
      <motion.g animate={mood === "success" ? { y: [0, 10, -74, 0, -26, 0] } : { y: 0 }} transition={{ duration: 0.8, delay: index * 0.05, times: [0, 0.12, 0.42, 0.7, 0.85, 1] }}>
        <motion.g key={shakes} animate={shakes ? { x: [0, -13, 11, -8, 6, -3, 0] } : undefined} transition={{ duration: 0.5, delay: index * 0.03 }}>
          <motion.g style={{ skewX: lean, originX: 0.5, originY: 1 }}>
            <g transform={`translate(${x} ${top})`}>
              {/* Open, the flap stands up and shows its darker inside; closed, it covers the eyes. */}
              <motion.path d={flapPath} fill={inside} stroke={inside} strokeWidth="10" strokeLinejoin="round" style={{ originY: 0 }} initial={false}
                animate={{ scaleY: mood === "hiding" ? 0 : mood === "success" ? -0.8 : mood === "error" ? -0.25 : -0.48 }} transition={mood === "hiding" ? { duration: 0.1, ease: "easeIn" } : { type: "spring", stiffness: 260, damping: 17, delay: 0.1 }} />
              <rect width={w} height={h + 40} rx="16" fill={body} />
              <motion.g style={{ x: faceX }} initial={false} animate={{ opacity: mood === "hiding" ? 0 : 1 }} transition={{ duration: 0.08, delay: mood === "hiding" ? 0.16 : 0 }}>
                {[-1, 1].map((side) => (
                  <g key={side} transform={`translate(${w / 2 + side * gap} ${eyeY})`}>
                    <motion.g animate={still ? undefined : { scaleY: [1, 1, 0.08, 1] }} transition={{ duration: 0.28, times: [0, 0.4, 0.7, 1], repeat: Infinity, repeatDelay: shape.blink }}>
                      <circle r={eye} fill="#fff" />
                      <motion.g style={{ x: lookX, y: lookY }}><motion.g initial={false} animate={{ x: peeking ? eye * 0.9 : 0 }} transition={{ duration: 0.25, repeat: peeking && !still ? Infinity : 0, repeatType: "reverse", repeatDelay: 1.1 }}>
                        <circle r={eye * 0.52} fill="#17152e" /><circle cx={eye * 0.17} cy={eye * -0.19} r={eye * 0.16} fill="#fff" /></motion.g></motion.g>
                    </motion.g>
                  </g>
                ))}
                <g transform={`translate(${w / 2} ${eyeY + eye + 13})`}><motion.path initial={false} animate={{ d: mouth }} transition={{ duration: 0.2 }} d={mouth} fill={mood === "success" ? "#17152e" : "none"} stroke="#17152e" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" /></g>
              </motion.g>
              <path d={`M0 ${h * 0.62}L${w / 2 - 10} ${h * 0.86}Q${w / 2} ${h * 0.9} ${w / 2 + 10} ${h * 0.86}L${w} ${h * 0.62}V${h + 40}H0Z`} fill={pocket} />
              <motion.path d={flapPath} fill={flap} stroke={flap} strokeWidth="10" strokeLinejoin="round" style={{ originY: 0 }} initial={false}
                animate={{ scaleY: mood === "hiding" ? 1 : 0, opacity: mood === "hiding" ? 1 : 0 }} transition={mood === "hiding" ? { scaleY: { type: "spring", stiffness: 300, damping: 18, delay: 0.08 + index * 0.03 }, opacity: { duration: 0.01, delay: 0.08 } } : { duration: 0.1 }} />
            </g>
          </motion.g>
        </motion.g>
      </motion.g>
    </motion.g>
  );
}

/** Decoration only: everything it expresses is also said in words by the form. */
export function EnvelopeStage({ mood, typed, shakes }: { mood: Mood; typed: number; shakes: number }) {
  const still = useReducedMotion() ?? false, svg = useRef<SVGSVGElement>(null);
  const targetX = useMotionValue(WIDTH / 2), targetY = useMotionValue(200), px = useSpring(targetX, { stiffness: 140, damping: 18 }), py = useSpring(targetY, { stiffness: 140, damping: 18 });
  const farX = useTransform(px, (v) => clamp((v - WIDTH / 2) / -40, 14)), farY = useTransform(py, (v) => clamp((v - 200) / -40, 10));
  useEffect(() => {
    if (still) return;
    if (mood === "reading") { targetX.set(640 + Math.min(typed, 32) * 14); targetY.set(290); return; }
    if (mood === "away") { targetX.set(-420); targetY.set(20); return; }
    if (mood === "success") { targetX.set(WIDTH / 2); targetY.set(-160); return; }
    const follow = (event: PointerEvent) => {
      const box = svg.current?.getBoundingClientRect();
      if (!box?.width) return;
      const scale = Math.max(box.width / WIDTH, box.height / FLOOR);
      targetX.set((event.clientX - box.left - box.width / 2) / scale + WIDTH / 2); targetY.set(FLOOR - (box.bottom - event.clientY) / scale);
    };
    window.addEventListener("pointermove", follow, { passive: true });
    return () => window.removeEventListener("pointermove", follow);
  }, [mood, typed, still, targetX, targetY]);
  return (
    <svg ref={svg} viewBox={`0 0 ${WIDTH} ${FLOOR}`} preserveAspectRatio="xMidYMax meet" aria-hidden className="absolute inset-x-0 bottom-0 mx-auto h-full w-full max-w-[720px] overflow-visible">
      <motion.g style={{ x: farX, y: farY }}>
        {LETTERS.map((l) => (
          <g key={l.x} transform={`translate(${l.x} ${l.y}) rotate(${l.r}) scale(${l.s})`} className="max-lg:hidden">
            <motion.g animate={still ? undefined : { y: [0, -12, 0], rotate: [0, 4, 0] }} transition={{ duration: l.t, repeat: Infinity, ease: "easeInOut" }}>
              <rect x="-26" y="-18" width="52" height="36" rx="5" fill="#6d66ee" /><path d="M-24 -15L0 4L24 -15" fill="none" stroke="#a9a5fa" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
            </motion.g>
          </g>
        ))}
      </motion.g>
      {mood === "success" && !still && BURST.map((b, i) => <motion.rect key={i} x={WIDTH / 2 - 9} y={FLOOR - 130} width="18" height="12" rx="2" fill={b.fill} initial={{ x: 0, y: 0, rotate: 0, opacity: 1 }} animate={{ x: b.x, y: [0, b.y, b.y + 90], rotate: b.r, opacity: [1, 1, 0] }} transition={{ duration: 0.9, ease: "easeOut" }} />)}
      {FAMILY.map((shape, i) => <Envelope key={shape.name} shape={shape} index={i} mood={mood} shakes={shakes} px={px} py={py} still={still} />)}
    </svg>
  );
}
