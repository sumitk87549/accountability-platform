import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

const DAYS_PER_MONTH = 30;

export function formatDurationDays(days: number): string {
  if (days >= DAYS_PER_MONTH && days % DAYS_PER_MONTH === 0) {
    const months = days / DAYS_PER_MONTH;
    return `${months} ${months === 1 ? "month" : "months"} (${days} days)`;
  }
  return `${days} ${days === 1 ? "day" : "days"}`;
}

export function initialsFromEmail(email: string): string {
  return email.slice(0, 2).toUpperCase();
}
