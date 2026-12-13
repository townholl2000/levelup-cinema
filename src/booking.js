import { shallowRef } from "vue";
import { byId, reserved } from "./store";

export const booking = shallowRef(null);
export function startBooking(
  movieId,
  sessionId = null,
  chosen = [],
  date = null,
  offer = null,
) {
  booking.value = { movieId, sessionId, chosen, date, offer };
}
export function seatsLeft(session) {
  const hall = byId("halls", session.hallId);
  return hall ? hall.rows * hall.columns - reserved(session.id).length : 0;
}
export const screeningDates = (sessions) => [
  ...new Set(sessions.map((s) => s.date)),
];
