import {
  Bot,
  Clock,
  Globe,
  LayoutDashboard,
  ListChecks,
  type LucideIcon,
  Plug,
  Settings,
  User,
  Wallet,
  Workflow,
} from "lucide-react";

export interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
  description: string;
}

export const NAV_ITEMS: readonly NavItem[] = [
  {
    href: "/",
    label: "Overview",
    icon: LayoutDashboard,
    description: "Summary of surveys, rewards and system status.",
  },
  {
    href: "/surveys",
    label: "Surveys",
    icon: ListChecks,
    description: "Discovered and manually added surveys.",
  },
  {
    href: "/platforms",
    label: "Platforms",
    icon: Plug,
    description: "Survey platforms and their integration status.",
  },
  {
    href: "/automation",
    label: "Automation",
    icon: Workflow,
    description: "Scheduled workflows and execution history.",
  },
  {
    href: "/browser",
    label: "Browser assistant",
    icon: Globe,
    description: "Open allowlisted survey pages with approval checkpoints. Never submits.",
  },
  {
    href: "/assistant",
    label: "AI Assistant",
    icon: Bot,
    description: "Translate and explain survey questions.",
  },
  {
    href: "/profile",
    label: "My Profile",
    icon: User,
    description: "Verified facts you control and consent settings.",
  },
  {
    href: "/earnings",
    label: "Earnings",
    icon: Wallet,
    description: "Estimated, pending and confirmed rewards.",
  },
  {
    href: "/history",
    label: "History",
    icon: Clock,
    description: "Activity log and survey status history.",
  },
  {
    href: "/settings",
    label: "Settings",
    icon: Settings,
    description: "Access token, privacy, data export and backups.",
  },
];

export function isActive(pathname: string, href: string): boolean {
  if (href === "/") return pathname === "/";
  return pathname === href || pathname.startsWith(`${href}/`);
}
