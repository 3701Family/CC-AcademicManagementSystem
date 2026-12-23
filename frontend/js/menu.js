/**
 * Sidebar is generated from session roles/permissions. This is a usability
 * boundary only; the backend remains the authoritative authorization check.
 */
export function getMenu(session) {
  const sections = [];
  sections.push({
    title: "工作台",
    items: [{ label: "工作台", route: "dashboard", icon: "dashboard" }],
  });
  return sections;
}
