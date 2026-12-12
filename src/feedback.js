import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
export function useFeedback() {
  const toast = useToast(),
    dialog = useConfirm();
  async function run(action, message) {
    try {
      await action();
      if (message)
        toast.add({ severity: "success", summary: message, life: 2400 });
      return true;
    } catch (e) {
      toast.add({ severity: "error", summary: e.message, life: 4200 });
      return false;
    }
  }
  function ask(message, action, button = "Delete") {
    dialog.require({
      header: button + "?",
      message,
      acceptLabel: button,
      rejectLabel: "Go back",
      acceptProps: { severity: "danger" },
      rejectProps: { severity: "secondary", outlined: true },
      accept: async () => {
        try {
          await action();
          toast.add({
            severity: "success",
            summary: "Changes saved",
            life: 2200,
          });
        } catch (e) {
          toast.add({ severity: "error", summary: e.message, life: 4200 });
        }
      },
    });
  }
  return { run, ask };
}
