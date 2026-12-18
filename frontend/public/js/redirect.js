const l = window.location
window.__kbsbInitialSearch = l.search || ""
if (l.hostname == "bycco.be") {
  location.replace(`${l.protocol}//www.bycco.be${l.pathname}${l.search}`)
}
if (
  (l.pathname === "/tools/tournament_registrations" ||
    l.pathname === "/tools/tournament_registrations/") &&
  window.top === window.self
) {
  location.replace(`https://tools.kbsb.cloud/tournament-registrations${l.search}${l.hash}`)
}