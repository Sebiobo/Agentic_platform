import type { InputHTMLAttributes, ReactNode } from "react";
import styles from "./AuthField.module.css";

type AuthFieldProps = InputHTMLAttributes<HTMLInputElement> & {
  id: string;
  label: string;
  children?: ReactNode;
};

export default function AuthField({
  id,
  label,
  children,
  ...inputProps
}: AuthFieldProps) {
  return (
    <div className={styles.field}>
      <label className={styles.label} htmlFor={id}>
        {label}
      </label>

      <input id={id} className={styles.input} {...inputProps} />

      {children}
    </div>
  );
}
