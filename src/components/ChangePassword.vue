<script setup>
import { ref } from "vue";
import { api } from "../auth";
const visible = ref(false),
  busy = ref(false),
  current = ref(""),
  password = ref(""),
  confirm = ref(""),
  error = ref(""),
  done = ref(false);
function clear() {
  current.value = password.value = confirm.value = error.value = "";
}
async function change() {
  if (busy.value) return;
  error.value = "";
  if (password.value !== confirm.value) {
    error.value = "New passwords do not match.";
    return;
  }
  if (current.value === password.value) {
    error.value = "Use a different password.";
    return;
  }
  busy.value = true;
  try {
    await api("auth/password", {
      method: "PATCH",
      body: JSON.stringify({
        current: current.value,
        password: password.value,
      }),
    });
    visible.value = false;
    done.value = true;
  } catch (e) {
    error.value = e.message;
  } finally {
    busy.value = false;
    current.value = "";
  }
}
</script>
<template>
  <div class="password-settings">
    <button
      class="link"
      type="button"
      @click="
        done = false;
        visible = true;
      "
    >
      <i class="pi pi-key" /> Change password
    </button>
    <p v-if="done" class="success" role="status">
      Password updated. Other sessions have been signed out.
    </p>
  </div>
  <Dialog
    v-model:visible="visible"
    header="Change password"
    class="account-dialog"
    modal
    :draggable="false"
    :closable="!busy"
    :close-on-escape="!busy"
    @hide="clear"
  >
    <form class="stack password-editor" @submit.prevent="change">
      <label
        >Current password<InputText
          type="password"
          autocomplete="current-password"
          required
          maxlength="128"
          v-model="current"
      /></label>
      <label
        >New password<InputText
          type="password"
          autocomplete="new-password"
          required
          minlength="8"
          maxlength="128"
          placeholder="At least 8 characters"
          v-model="password"
      /></label>
      <label
        >Confirm new password<InputText
          type="password"
          autocomplete="new-password"
          required
          minlength="8"
          maxlength="128"
          v-model="confirm"
      /></label>
      <small>You'll stay signed in here. Other sessions will end.</small>
      <p class="error" v-if="error" role="alert">{{ error }}</p>
      <Button
        type="submit"
        label="Update password"
        icon="pi pi-lock"
        :loading="busy"
        :disabled="busy"
      />
    </form>
  </Dialog>
</template>
<style scoped>
.password-settings {
  margin-top: 20px;
}
.password-settings .success {
  margin-top: 10px;
  color: var(--green);
  font-size: 14px;
}
.password-editor small {
  color: var(--muted);
}
</style>
