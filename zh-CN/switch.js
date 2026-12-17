async function label() {
  const { zh } = await chrome.storage.local.get({ zh: true });
  await chrome.action.setBadgeText({ text: zh ? '中' : 'EN' });
  await chrome.action.setTitle({ title: zh ? 'TrenTorch · Switch to English' : 'TrenTorch · 切换到简体中文' });
}

chrome.action.onClicked.addListener(async () => {
  const { zh } = await chrome.storage.local.get({ zh: true });
  await chrome.storage.local.set({ zh: !zh });
  await label();
});
chrome.runtime.onInstalled.addListener(label);
chrome.runtime.onStartup.addListener(label);
