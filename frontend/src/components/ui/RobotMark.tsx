import styles from "./RobotMark.module.css";

type RobotMarkProps = {
  className?: string;
  size?: number;
};

export default function RobotMark({ className, size = 96 }: RobotMarkProps) {
  return (
    <svg
      className={`${styles.mark} ${className ?? ""}`}
      width={size}
      height={size}
      viewBox="0 0 96 96"
      aria-hidden="true"
      focusable="false"
    >
      <rect
        className={styles.robotFill}
        x="14"
        y="26"
        width="68"
        height="54"
        rx="18"
      />
      <path className={styles.accentFill} d="M14 44Q14 10 48 10Q82 10 82 44Z" />
      <rect className={styles.accentFill} x="8" y="40" width="80" height="7" rx="3" />
      <rect className={styles.inkFill} x="24" y="52" width="48" height="20" rx="9" />
      <circle className={styles.tealFill} cx="38" cy="62" r="4.5" />
      <circle className={styles.tealFill} cx="58" cy="62" r="4.5" />
    </svg>
  );
}
