import {
  Activity,
  BarChart3,
  Bell,
  Database,
  Grid3x3,
  Info,
  LayoutDashboard,
  PlayCircle,
  Server,
  Settings,
  Upload,
  type LucideIcon,
} from 'lucide-react';
import type { Role } from '@/api/types';

export interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  minRole: Role;
}

export const NAV_ITEMS: NavItem[] = [
  { to: '/', label: 'Tổng quan', icon: LayoutDashboard, minRole: 'VIEWER' },
  { to: '/alerts', label: 'Cảnh báo', icon: Bell, minRole: 'VIEWER' },
  { to: '/hosts', label: 'Host', icon: Server, minRole: 'VIEWER' },
  { to: '/models', label: 'So sánh mô hình', icon: BarChart3, minRole: 'VIEWER' },
  { to: '/attack', label: 'ATT&CK', icon: Grid3x3, minRole: 'VIEWER' },
  { to: '/replay', label: 'Phát lại', icon: PlayCircle, minRole: 'ANALYST' },
  { to: '/upload', label: 'Tải lên log', icon: Upload, minRole: 'ANALYST' },
  { to: '/benchmark', label: 'Benchmark', icon: Database, minRole: 'VIEWER' },
  { to: '/admin', label: 'Quản trị', icon: Settings, minRole: 'ADMIN' },
  { to: '/about', label: 'Giới thiệu', icon: Info, minRole: 'VIEWER' },
];

export const BRAND_ICON = Activity;
