import { Cpu, Gauge, HardDrive, MemoryStick, PowerOff, type LucideIcon } from "lucide-react";

/** One icon per fault type, shared by the quick buttons and the scenario cards. */
export const FAULT_ICONS: Record<string, LucideIcon> = {
  high_cpu: Cpu,
  traffic_surge: Gauge,
  disk_full: HardDrive,
  memory_leak: MemoryStick,
  service_down: PowerOff,
};
