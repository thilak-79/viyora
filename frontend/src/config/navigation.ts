import {
  Award,
  BarChart3,
  Building2,
  ClipboardCheck,
  Compass,
  FileText,
  Landmark,
  LayoutDashboard,
  Map,
  TrendingUp,
  type LucideIcon,
} from 'lucide-react'

export interface NavItem {
  title: string
  path: string
  icon: LucideIcon
  description: string
}

export const NAV_ITEMS: NavItem[] = [
  {
    title: 'Dashboard',
    path: '/',
    icon: LayoutDashboard,
    description: 'Executive overview of funding readiness, active opportunities, and key metrics.',
  },
  {
    title: 'Business Profile',
    path: '/business-profile',
    icon: Building2,
    description: 'Company details, legal structure, industry classification, and core credentials.',
  },
  {
    title: 'Financing Discovery',
    path: '/financing-discovery',
    icon: Landmark,
    description: 'Explore tailored grants, credit facilities, and institutional financing programs.',
  },
  {
    title: 'Tender Discovery',
    path: '/tender-discovery',
    icon: Compass,
    description: 'Track public and private procurement tenders aligned with your capabilities.',
  },
  {
    title: 'Eligibility Assessment',
    path: '/eligibility-assessment',
    icon: ClipboardCheck,
    description: 'Evaluate qualification criteria across financing and tender opportunities.',
  },
  {
    title: 'Financial Analysis',
    path: '/financial-analysis',
    icon: TrendingUp,
    description: 'Review liquidity, solvency, cash flow health, and financial ratios.',
  },
  {
    title: 'Competitor Analysis',
    path: '/competitor-analysis',
    icon: BarChart3,
    description: 'Benchmark positioning, win rates, and market share against peers.',
  },
  {
    title: 'Business Readiness',
    path: '/business-readiness',
    icon: Award,
    description: 'Monitor compliance, documentation, and operational readiness scores.',
  },
  {
    title: 'Roadmap',
    path: '/roadmap',
    icon: Map,
    description: 'Prioritized action plan and milestones to unlock capital and contracts.',
  },
  {
    title: 'Reports',
    path: '/reports',
    icon: FileText,
    description: 'Generate and export investor-ready summaries and compliance reports.',
  },
]
