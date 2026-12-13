<script setup>
import { ref, onUnmounted, nextTick } from "vue";
import { api, refresh } from "../auth";
const code = ref(""),
  result = ref(null),
  busy = ref(false),
  error = ref(""),
  camera = ref(false),
  video = ref(null),
  picker = ref(null);
const labels = {
  valid: [
    "Ready for entry",
    "Check the screening and admit everyone on this ticket together.",
  ],
  early: [
    "Valid · Entry opens later",
    "Check the ticket again when admission opens.",
  ],
  used: ["Already used", "This group has already checked in."],
  ended: ["Screening ended", "Entry for this screening is closed."],
  refund: [
    "Refund under review",
    "Resolve the request in Bookings before admission.",
  ],
  admitted: ["Checked in", "The code has been redeemed for all seats."],
};
let stream,
  timer,
  round = 0,
  reader;
const canvas = document.createElement("canvas");
const context = canvas.getContext("2d", { willReadFrequently: true });
function stop() {
  ++round;
  clearTimeout(timer);
  stream?.getTracks().forEach((track) => track.stop());
  if (video.value) video.value.srcObject = null;
  stream = null;
  camera.value = false;
}
function clear() {
  stop();
  code.value = error.value = "";
  result.value = null;
}
function onHidden() {
  if (document.hidden) stop();
}
document.addEventListener("visibilitychange", onHidden);
onUnmounted(() => {
  stop();
  document.removeEventListener("visibilitychange", onHidden);
});
async function check(admit = false) {
  if (busy.value || !code.value.trim()) return;
  if (admit && result.value?.status !== "valid") return;
  stop();
  busy.value = true;
  error.value = "";
  try {
    result.value = await api(
      "admin/tickets/" + (admit ? "check-in" : "verify"),
      { method: "POST", body: JSON.stringify({ code: code.value.trim() }) },
    );
    if (admit) refresh().catch(() => {});
  } catch (e) {
    result.value = null;
    error.value = e.message;
  } finally {
    busy.value = false;
  }
}
function readFrame(source, w, h) {
  const scale = Math.min(1, 1280 / Math.max(w, h));
  canvas.width = Math.max(1, Math.round(w * scale));
  canvas.height = Math.max(1, Math.round(h * scale));
  context.drawImage(source, 0, 0, canvas.width, canvas.height);
  const pixels = context.getImageData(0, 0, canvas.width, canvas.height);
  return reader(pixels.data, canvas.width, canvas.height)?.data || "";
}
async function scan() {
  clear();
  camera.value = true;
  const token = round;
  let feed;
  try {
    reader ??= (await import("jsqr")).default;
    if (token !== round) return;
    feed = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: "environment" } },
      audio: false,
    });
    if (token !== round) {
      feed.getTracks().forEach((t) => t.stop());
      return;
    }
    stream = feed;
    await nextTick();
    if (!video.value || token !== round) return;
    video.value.srcObject = feed;
    await video.value.play();
    const next = () => {
      if (token !== round || !video.value) return;
      const v = video.value;
      if (v.readyState >= 2 && v.videoWidth > 0) {
        const found = readFrame(v, v.videoWidth, v.videoHeight);
        if (found) {
          code.value = found;
          check();
          return;
        }
      }
      timer = setTimeout(next, 220);
    };
    next();
  } catch {
    if (token === round) {
      stop();
      error.value =
        "Camera unavailable. Allow access on HTTPS or localhost, choose an image, or paste the ticket code.";
    }
  }
}
async function loadFile(event) {
  const file = event.target.files[0];
  event.target.value = "";
  if (!file) return;
  clear();
  busy.value = true;
  let img;
  try {
    if (file.size > 12 * 1024 * 1024) throw Error();
    reader ??= (await import("jsqr")).default;
    img = await createImageBitmap(file);
    code.value = readFrame(img, img.width, img.height);
    if (!code.value) throw Error();
  } catch {
    error.value = "No QR found. Choose a clear ticket image up to 12 MB.";
  } finally {
    img?.close();
    busy.value = false;
  }
  if (code.value) await check();
}
</script>
<template>
  <div class="split workspace-title"><h1>Ticket check</h1></div>
  <div class="check-layout">
    <div class="box scanner">
      <div class="eyebrow">Cinny · Almaty</div>
      <h2>Scan a ticket</h2>
      <p>Use the QR from My Tickets. One code covers the entire order.</p>
      <div class="scanner-screen" :class="{ live: camera }">
        <video v-if="camera" ref="video" autoplay playsinline muted></video>
        <i v-else class="pi pi-qrcode" />
      </div>
      <div class="capture-actions">
        <Button
          :label="camera ? 'Stop camera' : 'Use camera'"
          :icon="camera ? 'pi pi-times' : 'pi pi-camera'"
          :disabled="busy"
          @click="camera ? stop() : scan()"
        />
        <Button
          icon="pi pi-image"
          outlined
          label="Choose image"
          :disabled="busy"
          @click="picker.click()"
        />
        <input
          hidden
          ref="picker"
          type="file"
          accept="image/jpeg,image/png,image/webp"
          @change="loadFile"
          aria-label="QR image"
        />
      </div>
      <form class="stack" @submit.prevent="check()">
        <label
          >Ticket code<InputText
            v-model="code"
            :disabled="busy"
            placeholder="Paste or scan a code"
            maxlength="64"
            required
            autocomplete="off"
            @input="
              stop();
              result = null;
              error = '';
            "
        /></label>
        <Button
          label="Check ticket"
          icon="pi pi-search"
          type="submit"
          outlined
          :loading="busy"
          :disabled="busy || !code.trim()"
        />
      </form>
      <p v-if="error" role="alert" class="error">{{ error }}</p>
    </div>
    <section aria-live="polite" class="box result" :class="result?.status">
      <div v-if="result">
        <span class="eyebrow">#CN-{{ result.id }}</span>
        <h2>{{ labels[result.status][0] }}</h2>
        <p>{{ labels[result.status][1] }}</p>
        <dl>
          <div>
            <dt>Movie</dt>
            <dd>{{ result.title }}</dd>
          </div>
          <div>
            <dt>Showtime</dt>
            <dd>{{ result.screening }}</dd>
          </div>
          <div v-if="result.status === 'early'">
            <dt>Doors open</dt>
            <dd>{{ result.opens }}</dd>
          </div>
          <div>
            <dt>Hall</dt>
            <dd>{{ result.hall }}</dd>
          </div>
          <div>
            <dt>Seats</dt>
            <dd>{{ result.seats.join(", ") }}</dd>
          </div>
        </dl>
        <Button
          v-if="result.status === 'valid'"
          class="admit"
          :label="
            'Admit ' +
            result.seats.length +
            (result.seats.length === 1 ? ' guest' : ' guests')
          "
          icon="pi pi-check"
          :disabled="busy"
          @click="check(true)"
        />
        <button type="button" class="link" :disabled="busy" @click="clear">
          Next ticket <i class="pi pi-arrow-right" />
        </button>
      </div>
      <div v-else>
        <i class="pi pi-ticket preview-icon" />
        <h2>Waiting for a ticket</h2>
        <p>
          Entry opens 30 minutes before the screening. Checking a ticket leaves
          it valid until you confirm admission.
        </p>
      </div>
    </section>
  </div>
</template>
<style scoped>
.check-layout {
  display: grid;
  gap: 24px;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  max-width: 1000px;
  align-items: start;
}
.box {
  padding: clamp(18px, 2vw, 30px);
  min-width: 0;
}
h2 {
  font-size: 23px;
  margin: 8px 0;
  letter-spacing: -0.035em;
}
p,
dt {
  color: var(--muted);
  font-size: 14px;
}
.scanner-screen {
  min-height: 158px;
  margin-top: 22px;
  display: grid;
  place-items: center;
  color: var(--accent);
  background: var(--tint);
  border: 1px dashed var(--strong);
  border-radius: 14px;
  overflow: hidden;
}
.scanner-screen i {
  font-size: 52px;
}
video {
  display: block;
  width: 100%;
  max-height: 340px;
  background: #000;
}
.capture-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin: 16px 0 24px;
}
.capture-actions button {
  flex: 1 1 145px;
  white-space: nowrap;
}
.error {
  color: var(--red);
  margin-top: 14px;
}
.preview-icon {
  font-size: 28px;
  color: var(--accent);
}
.result.valid h2,
.result.admitted h2 {
  color: var(--green);
}
.result.used h2,
.result.ended h2 {
  color: var(--red);
}
.result.refund h2,
.result.early h2 {
  color: var(--gold);
}
.result dl {
  margin: 18px 0;
  border-top: 1px solid var(--line);
}
.result dl div {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  padding: 12px 0;
  border-bottom: 1px solid var(--line);
}
.result dd {
  font-weight: 700;
  text-align: right;
  overflow-wrap: anywhere;
}
.admit {
  display: flex;
  width: 100%;
  margin-bottom: 18px;
}
@media (max-width: 850px) {
  .check-layout {
    grid-template-columns: minmax(0, 1fr);
    gap: 16px;
  }
  .result:has(dl) {
    grid-row: 1;
  }
}
</style>
