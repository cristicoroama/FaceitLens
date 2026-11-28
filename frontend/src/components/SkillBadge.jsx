import { FaceitLevel } from "./RankIcons.jsx";

export default function SkillBadge({ level, size = 32 }) {
  return <FaceitLevel level={level} size={size} />;
}
