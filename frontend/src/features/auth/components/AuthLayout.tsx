import type { ReactNode } from "react";
import styles from "./AuthLayout.module.css";

type AuthLayoutProps = {
  title: string;
  footer: ReactNode;
  children: ReactNode;
};

export default function AuthLayout({ title, footer, children }: AuthLayoutProps) {
  return (
    <>
      <h1 className={styles.title}>{title}</h1>
      {children}
      <p className={styles.footer}>{footer}</p>
    </>
  );
}
