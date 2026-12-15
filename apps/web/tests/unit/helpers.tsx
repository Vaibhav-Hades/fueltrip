import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { IntlProvider } from "use-intl";

import en from "@/messages/en.json";
import hi from "@/messages/hi.json";

export function renderIntl(ui: ReactElement, locale: "en" | "hi" = "en") {
  return render(<IntlProvider locale={locale} messages={locale === "en" ? en : hi} timeZone="Asia/Kolkata">{ui}</IntlProvider>);
}
