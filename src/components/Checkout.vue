<script setup>
import { computed, ref } from "vue";
import { api, refresh, paymentChecks, me, db } from "../auth";
import { money, dateLabel } from "../data";
import { useToast } from "primevue/usetoast";
import Poster from "./Poster.vue";
import { QrcodeSvg } from "qrcode.vue";
const props = defineProps({ ticket: Object, time: String });
const emit = defineEmits(["close", "paid"]);
const toast = useToast();
const methods = [
  ["Kaspi QR", "qrcode"],
  ["Bank Card", "credit-card"],
  ["Apple Pay", "apple"],
];
const method = ref(methods[0][0]),
  paying = ref(false);
const verification = computed(() => paymentChecks.get(props.ticket.id));
async function reconcile(id, confirmed) {
  // Once the server has accepted a payment, retry only the read.
  try {
    await refresh();
  } catch {
    return;
  }
  const order = db.bookings.find((t) => t.id === id);
  if (order?.status === "confirmed") {
    toast.add({
      severity: "success",
      summary: "Demo payment complete · Ticket confirmed",
      life: 2600,
    });
    emit("paid");
  } else if (order?.status === "pending" && !confirmed) {
    paymentChecks.delete(id);
    toast.add({
      severity: "warn",
      summary: "Payment not confirmed. Your hold is still active.",
      life: 4500,
    });
  }
}
async function pay() {
  if (paying.value || (!verification.value && props.time === "00:00")) return;
  const id = props.ticket.id,
    user = me.value?.id;
  paying.value = true;
  try {
    if (!verification.value) {
      try {
        await api("bookings/" + id + "/pay", {
          method: "POST",
          body: JSON.stringify({ method: method.value }),
        });
        paymentChecks.set(id, { user, confirmed: true });
      } catch (e) {
        if (e.status === 401 || e.status === 403 || e.status === 400) {
          toast.add({ severity: "error", summary: e.message, life: 4500 });
          return;
        }
        paymentChecks.set(id, { user, confirmed: false });
      }
    }
    await reconcile(id, paymentChecks.get(id)?.confirmed);
  } finally {
    paying.value = false;
  }
}
</script>
<template>
  <Dialog
    visible
    modal
    :draggable="false"
    :closable="!paying"
    :closeOnEscape="!paying"
    class="pay-dialog"
    header="Checkout"
    @update:visible="emit('close')"
  >
    <div class="pay-top">
      <Poster :movie="ticket.m" />
      <div>
        <h3>{{ ticket.m.title }}</h3>
        <small
          >{{ dateLabel(ticket.s.date) }} · {{ ticket.s.time }} ·
          {{ ticket.h.name }}</small
        >
        <p>Seats {{ ticket.seats.join(", ") }}</p>
      </div>
    </div>
    <div v-if="verification" class="payment-result" role="status">
      <i
        :class="verification.confirmed ? 'pi pi-check-circle' : 'pi pi-cloud'"
      />
      <h3>
        {{
          verification.confirmed ? "Payment confirmed" : "Checking your payment"
        }}
      </h3>
      <p>
        {{
          verification.confirmed
            ? "Your ticket is saved. Refresh to see your QR code."
            : "We could not verify the result. Check the order before trying to pay again."
        }}
      </p>
    </div>
    <template v-else
      ><div class="hold">
        <i class="pi pi-clock" />Seats held for
        <strong role="timer">{{ time }}</strong>
      </div>
      <fieldset :disabled="paying">
        <legend>Payment method</legend>
        <label
          v-for="[name, icon] in methods"
          :key="name"
          :class="{ active: name === method }"
        >
          <i :class="'pi pi-' + icon" />{{ name }}
          <input v-model="method" type="radio" name="method" :value="name" />
        </label>
      </fieldset>
      <div class="demo">
        <QrcodeSvg
          v-if="method === 'Kaspi QR'"
          :size="92"
          :margin="4"
          :value="'Cinny demo only · CN-' + ticket.id + ' · No transfer'"
          aria-label="Sample QR code"
        />
        <i v-else class="pi pi-shield" />
        <div>
          <b>Demo payment</b>
          <p>
            {{
              method === "Kaspi QR"
                ? "Sample QR only. No scan required."
                : method === "Bank Card"
                  ? "Test card •••• 4242. No details required."
                  : "Simulated wallet. No device required."
            }}
            No money will be charged.
          </p>
        </div>
      </div>
      <div class="split bill">
        <span
          >{{ ticket.seats.length }} ×
          {{ money(ticket.total / ticket.seats.length) }}</span
        ><strong>{{ money(ticket.total) }}</strong>
      </div>
    </template>
    <template #footer>
      <Button
        v-if="verification"
        class="verify-payment"
        fluid
        icon="pi pi-refresh"
        :loading="paying"
        :disabled="paying"
        :label="
          verification.confirmed ? 'Refresh ticket' : 'Check payment status'
        "
        @click="pay"
      />
      <Button
        v-else
        class="pay-submit"
        :loading="paying"
        :disabled="paying || time === '00:00'"
        icon="pi pi-lock"
        :label="
          time === '00:00' ? 'Hold expired' : 'Pay ' + money(ticket.total)
        "
        @click="pay"
      />
    </template>
  </Dialog>
</template>
<style>
.pay-dialog .payment-result {
  padding: 24px;
  margin-top: 20px;
  background: var(--tint);
  border-radius: 14px;
  text-align: center;
}
.pay-dialog .payment-result i {
  font-size: 28px;
  color: var(--accent);
  margin-bottom: 8px;
}
.pay-dialog .verify-payment {
  width: 100%;
}
.p-dialog.pay-dialog {
  width: 508px;
}
.pay-dialog .pay-submit {
  width: 100%;
  min-height: 52px;
}
.pay-dialog .p-dialog-content {
  padding-bottom: 16px;
}
.pay-dialog .pay-top,
.pay-dialog .hold,
.pay-dialog label,
.pay-dialog .demo {
  display: flex;
  align-items: center;
  gap: 14px;
}
.pay-dialog .pay-top {
  padding: 14px 0;
  border-block: 1px solid var(--line);
}
.pay-dialog .poster {
  width: 62px;
  border-radius: 8px;
  flex: none;
}
.pay-dialog h3 {
  font-size: 18px;
  margin-bottom: 4px;
}
.pay-dialog p {
  font-size: 13px;
  line-height: 1.5;
}
.pay-dialog .pay-top p {
  max-height: 60px;
  overflow: auto;
  margin-top: 4px;
  color: var(--copy);
}
.pay-dialog .hold {
  color: var(--accent);
  gap: 8px;
  font-size: 14px;
  font-weight: 700;
  background: var(--tint);
  border-radius: 12px;
  margin: 16px 0;
  padding: 10px 14px;
}
.pay-dialog .hold strong {
  margin-left: auto;
  color: inherit;
  font-size: 18px;
  font-variant-numeric: tabular-nums;
}
.pay-dialog fieldset {
  padding: 0;
  border: 0;
  margin: 0;
  min-width: 0;
}
.pay-dialog legend {
  padding: 0;
  font-size: 16px;
  font-weight: 800;
  margin-bottom: 4px;
}
.pay-dialog label {
  border: 1px solid var(--line);
  border-radius: 12px;
  margin-top: 8px;
  min-height: 50px;
  padding: 0 16px;
  cursor: pointer;
  font-weight: 700;
  transition: background var(--fast);
}
.pay-dialog label.active,
.pay-dialog label:hover {
  border-color: var(--purple);
  background: var(--tint);
}
.pay-dialog label i {
  font-size: 19px;
}
.pay-dialog input {
  width: 18px;
  height: 18px;
  accent-color: var(--purple);
  margin-left: auto;
}
.pay-dialog .demo {
  margin-top: 16px;
  border-radius: 14px;
  background: var(--soft);
  padding: 12px 16px;
}
.pay-dialog .demo i {
  color: var(--accent);
  font-size: 24px;
}
.pay-dialog .demo svg {
  flex: none;
  border-radius: 8px;
}
.pay-dialog .demo p {
  margin-top: 3px;
}
.pay-dialog .bill {
  border-top: 1px dashed var(--strong);
  margin-top: 16px;
  padding-top: 12px;
  color: var(--muted);
}
.pay-dialog .bill strong {
  font-size: 22px;
}
@media (max-width: 500px), (max-height: 790px) {
  .pay-dialog .hold,
  .pay-dialog .bill,
  .pay-dialog .demo {
    margin-top: 10px;
  }
  .pay-dialog .hold {
    margin-bottom: 10px;
    padding: 7px 12px;
  }
  .pay-dialog .pay-top {
    padding: 9px 0;
  }
  .pay-dialog .demo {
    padding: 10px;
    gap: 10px;
  }
  .pay-dialog .demo svg {
    width: 76px;
    height: 76px;
  }
  .pay-dialog label {
    min-height: 44px;
  }
  .pay-dialog h3 {
    font-size: 16px;
  }
  .pay-dialog .poster {
    width: 48px;
  }
}
</style>
