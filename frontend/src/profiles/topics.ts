export const profileTopics = {
  structure: ["Cell structure & adhesion", "细胞结构与黏附"],
  transport: ["Membranes & transport", "膜与转运"],
  nucleic: ["Nucleus, DNA & RNA", "细胞核与核酸"],
  proteostasis: ["Protein synthesis & turnover", "蛋白合成与周转"],
  enzymes: ["Metabolism & energy", "代谢与能量"],
  signaling: ["Signaling & interactions", "信号与相互作用"],
} as const;
export type ProfileTopic = keyof typeof profileTopics;

export function topicLabel(key: ProfileTopic, zh: boolean) {
  return profileTopics[key][zh ? 1 : 0];
}

export function readTopic(value: string | null): ProfileTopic | "" {
  return value && Object.prototype.hasOwnProperty.call(profileTopics, value) ? value as ProfileTopic : "";
}

// The original six source groups have narrower names than the current
// navigation. A topic is a browsing aid and does not annotate a new protein.
const firstTopics: Record<string, ProfileTopic> = {
  nucleus: "nucleic", cytoskeleton: "structure", matrix: "structure",
  junction: "structure", scaffold: "signaling", coat: "transport",
};
export function topicOf(profile: { id: string; group: string }): ProfileTopic {
  if (profile.id === "PF00011") return "proteostasis";
  if (profile.id === "PF00030") return "structure";
  const key = readTopic(profile.group) || firstTopics[profile.group];
  if (!key) throw Error("Unknown profile topic");
  return key;
}
