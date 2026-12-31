/* What Automatic risks and when to use Manual (0.11.0b3). The same words in the
   first setup, next to the message box and in Settings: whoever chooses
   Automatic has read them. */
"use strict";
window.Supervision = (() => {
  const { h, modal } = UI;
  const t = (key) => I18n.t(key);
  const list = (key) => h("ul", t(`supervision.${key}`).split("\n").map((line) => h("li", line)));

  function guide() {
    return h("div.supervision-guide",
      h("p", h("strong", t("supervision.riskTitle"))), list("risks"),
      h("p", h("strong", t("supervision.whenTitle"))), list("when"),
      h("p.muted", t("supervision.whenRule")));
  }

  /* Automatic is switched on only here, after its risks. */
  const confirm = () => modal(t("supervision.confirmTitle"), guide(), [
    { label: t("supervision.keepManual"), value: false, kind: "primary" },
    { label: t("supervision.useAutomatic"), value: true }]);

  const show = () => modal(t("supervision.whenLink"), guide(),
    [{ label: t("common.close"), value: null, kind: "primary" }]);

  return { guide, confirm, show };
})();
