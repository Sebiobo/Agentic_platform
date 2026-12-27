import { useState, type MouseEvent } from "react";
import styles from "./ConstructionIllustration.module.css";

const FLOOR_NAMES = ["authentication", "database", "API", "interface", "tests"];

type ConstructionIllustrationProps = {
  floorCount?: number;
  className?: string;
};

function clampOffset(value: number): number {
  return Math.max(-4, Math.min(4, value));
}

export default function ConstructionIllustration({
  floorCount = 2,
  className,
}: ConstructionIllustrationProps) {
  const [eyeOffset, setEyeOffset] = useState({ x: 0, y: 0 });
  const floors = FLOOR_NAMES.slice(0, Math.max(0, Math.min(5, floorCount)));

  function handleMouseMove(event: MouseEvent<SVGSVGElement>) {
    const rect = event.currentTarget.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const relativeX = ((event.clientX - rect.left) / rect.width - 0.5) * 2;
    const relativeY = ((event.clientY - rect.top) / rect.height - 0.5) * 2;
    setEyeOffset({
      x: clampOffset(relativeX * 4),
      y: clampOffset(relativeY * 4),
    });
  }

  return (
    <svg
      className={`${styles.illustration} ${className ?? ""}`}
      viewBox="0 0 640 500"
      preserveAspectRatio="xMidYMid meet"
      role="img"
      aria-label="Builder robot, crane and excavator beside a building under construction"
      onMouseMove={handleMouseMove}
      onMouseLeave={() => setEyeOffset({ x: 0, y: 0 })}
    >
      <rect className={styles.ground} x="0" y="456" width="640" height="44" />

      {/* Crane */}
      <g className={styles.craneStroke}>
        <line x1="330" y1="52" x2="330" y2="456" />
        <line x1="330" y1="76" x2="580" y2="76" />
        <line x1="330" y1="76" x2="238" y2="76" />
        <line x1="330" y1="52" x2="576" y2="76" />
        <line x1="330" y1="52" x2="242" y2="76" />
      </g>
      <circle className={styles.lamp} cx="330" cy="48" r="6" />
      <rect className={styles.accentFill} x="232" y="76" width="26" height="30" rx="3" />

      <g className={styles.trolley}>
        <rect className={styles.inkFill} x="322" y="70" width="16" height="12" rx="2" />
        <g className={styles.cable}>
          <line className={styles.cableLine} x1="330" y1="82" x2="330" y2="170" />
          <line className={styles.cableLine} x1="330" y1="140" x2="310" y2="170" />
          <line className={styles.cableLine} x1="330" y1="140" x2="350" y2="170" />
          <rect className={styles.tealFill} x="298" y="170" width="64" height="30" rx="3" />
        </g>
      </g>

      {/* Building floors */}
      {floors.map((name, index) => {
        const y = 412 - 46 * index;
        return (
          <g
            key={name}
            className={styles.floor}
            style={{ animationDelay: `${index * 120}ms` }}
          >
            <rect className={styles.floorRect} x="360" y={y} width="170" height="44" rx="3" />
            <text className={styles.floorLabel} x="445" y={y + 28} textAnchor="middle">
              {name}
            </text>
          </g>
        );
      })}

      {/* Excavator */}
      <g>
        <rect className={styles.inkFill} x="36" y="434" width="92" height="14" rx="7" />
        <rect className={styles.accentFill} x="48" y="402" width="64" height="34" rx="8" />
        <rect className={styles.inkFill} x="84" y="368" width="30" height="38" rx="6" />
        <rect className={styles.tealFill} x="90" y="374" width="18" height="15" rx="3" />
        <g className={styles.dig}>
          <polyline
            className={styles.digArm}
            points="96,424 138,358 162,390"
          />
          <path className={styles.inkFill} d="M162 390 L184 402 L162 410 Z" />
        </g>
      </g>

      {/* Robot */}
      <g>
        <rect className={styles.inkFill} x="176" y="438" width="22" height="10" rx="3" />
        <rect className={styles.inkFill} x="204" y="438" width="22" height="10" rx="3" />
        <g className={styles.waveArm}>
          <line className={styles.robotStroke} x1="220" y1="390" x2="258" y2="358" />
          <circle className={styles.tealFill} cx="260" cy="356" r="7" />
        </g>
        <rect
          className={styles.robotFill}
          x="156"
          y="382"
          width="12"
          height="38"
          rx="6"
          transform="rotate(12 162 386)"
        />
        <rect className={styles.robotOutline} x="168" y="374" width="56" height="66" rx="10" />
        <rect className={styles.tealFill} x="182" y="388" width="28" height="18" rx="4" />
        <rect className={styles.robotFill} x="189" y="356" width="14" height="20" />
        <rect className={styles.robotFill} x="162" y="310" width="68" height="54" rx="18" />
        <path className={styles.accentFill} d="M162 328Q162 294 196 294Q230 294 230 328Z" />
        <rect className={styles.accentFill} x="156" y="324" width="80" height="7" rx="3" />
        <rect className={styles.inkFill} x="172" y="336" width="48" height="20" rx="9" />
        <g transform={`translate(${eyeOffset.x} ${eyeOffset.y})`}>
          <g className={styles.blink}>
            <circle className={styles.tealFill} cx="184" cy="346" r="4.5" />
            <circle className={styles.tealFill} cx="208" cy="346" r="4.5" />
          </g>
        </g>
      </g>
    </svg>
  );
}
