"""Apply the HUNTX redesign to mobile/App.js, backend/app/main.py, web/index.html,
mobile/package.json and README.md. Run from the repository root after:
    npx --yes prettier@3.3.3 --parser babel mobile/App.js > /tmp/App.pretty.js
"""
import json, pathlib, re, sys

ROOT = pathlib.Path(".")
src = pathlib.Path("/tmp/App.pretty.js").read_text()

def rep(old, new, count=1, src_text=None):
    global src
    target = src if src_text is None else src_text
    n = target.count(old)
    if n < count:
        raise SystemExit("MISSING ANCHOR (%d found, need %d): %r" % (n, count, old[:120]))
    updated = target.replace(old, new, count)
    if src_text is None:
        src = updated
    return updated

# 1. mobile/App.js
rep('import CRAWLER_HTML from "./crawlerHtml";\n',
    'import CRAWLER_HTML from "./crawlerHtml";\n'
    'import { LinearGradient } from "expo-linear-gradient";\n'
    'import { formatUsd } from "./currency";\n'
    '\n'
    'const C = {\n'
    '  bg: "#06060A",\n'
    '  card: "#0E0E16",\n'
    '  input: "#141420",\n'
    '  border: "#1F1F2E",\n'
    '  cyan: "#00D9F5",\n'
    '  violet: "#7C3AED",\n'
    '  profit: "#00F5A0",\n'
    '  loss: "#FF3B6B",\n'
    '  warning: "#F59E0B",\n'
    '  text: "#F8FAFC",\n'
    '  muted: "#64748B",\n'
    '};\n')

rep('  const [activeTab, setActiveTab] = useState("home");\n',
    '  const [activeTab, setActiveTab] = useState("market");\n'
    '  const [radarSearchMode, setRadarSearchMode] = useState("tokens");\n'
    '  const [walletView, setWalletView] = useState("track");\n')
rep('  const [chartStatus, setChartStatus] = useState("");\n',
    '  const [chartStatus, setChartStatus] = useState("");\n'
    '  const [chartZoom, setChartZoom] = useState(8);\n')
rep('  const [maxTradeUsd, setMaxTradeUsd] = useState(2),',
    '  const [maxTradeUsd, setMaxTradeUsd] = useState(200),')
rep('    maxTradeUsd: "2",', '    maxTradeUsd: "200",')
rep('    if (activeTab === "auto" && authToken) loadSpiderWallet();',
    '    if ((activeTab === "auto" || activeTab === "wallet") && authToken)\n      loadSpiderWallet();')

rep('''          <BrandLogo />
          <Text style={s.sub}>MULTI-CHAIN INTELLIGENCE · MOBILE</Text>''',
'''          <View style={s.topHeader}>
            <View style={{ flex: 1 }}>
              <BrandLogo />
              <Text style={s.sub}>MULTI-CHAIN INTELLIGENCE</Text>
            </View>
            <View style={s.headerIcons}>
              <Pressable
                accessibilityRole="button"
                accessibilityLabel="Alerts and notifications"
                onPress={() => setActiveTab("alerts")}
                style={[s.iconBtn, activeTab === "alerts" && s.iconBtnActive]}
              >
                <Text style={s.iconGlyph}>🔔</Text>
                <Text style={s.iconLabel}>ALERTS</Text>
              </Pressable>
              <Pressable
                accessibilityRole="button"
                accessibilityLabel="Account, subscription and settings"
                onPress={() => setActiveTab("account")}
                style={[s.iconBtn, activeTab === "account" && s.iconBtnActive]}
              >
                <Text style={s.iconGlyph}>◎</Text>
                <Text style={s.iconLabel}>ACCOUNT</Text>
              </Pressable>
            </View>
          </View>''')

rep('''                home: "LIVE DISCOVERY",
                market: "MARKET RADAR",
                wallet: "WALLET SEARCH",
                twitter: "X INTELLIGENCE",
                global: "GLOBAL SEARCH",
                signals: "PREMIUM SIGNALS",
                auto: "AUTOMATION",
                account: "YOUR HUNTX ACCOUNT",''',
'''                home: "RADAR · LIVE SPIDER FEED",
                market: "RADAR · MARKET & RESEARCH",
                wallet: "WALLET",
                twitter: "RADAR · X RESEARCH",
                global: "RADAR · GLOBAL SEARCH",
                signals: "SIGNALS",
                auto: "AUTO · AUTOMATED TRADING",
                assistant: "SPIDER AI",
                account: "ACCOUNT",
                alerts: "ALERTS",''')

radar_bar = '''                <View style={s.radarBar}>
                  <Text style={s.section}>RESEARCH SEARCH</Text>
                  <View style={s.segmentRow}>
                    {[
                      ["tokens", "TOKENS"],
                      ["wallets", "WALLETS"],
                      ["x", "X POSTS"],
                    ].map(([mode, label]) => (
                      <Pressable
                        key={mode}
                        accessibilityRole="button"
                        onPress={() => setRadarSearchMode(mode)}
                        style={[
                          s.segPill,
                          radarSearchMode === mode && s.segPillActive,
                        ]}
                      >
                        <Text
                          style={[
                            s.segPillText,
                            radarSearchMode === mode && s.segPillTextActive,
                          ]}
                        >
                          {label}
                        </Text>
                      </Pressable>
                    ))}
                  </View>
                  <View style={s.searchRow}>
                    {radarSearchMode === "tokens" && (
                      <TextInput
                        value={spiderQuery}
                        onChangeText={setSpiderQuery}
                        placeholder="Token name, symbol or contract"
                        placeholderTextColor={C.muted}
                        style={[s.input, { flex: 1, marginTop: 0, marginBottom: 0 }]}
                      />
                    )}
                    {radarSearchMode === "wallets" && (
                      <TextInput
                        value={walletAddress}
                        onChangeText={setWalletAddress}
                        autoCapitalize="none"
                        placeholder="Public Solana wallet address"
                        placeholderTextColor={C.muted}
                        style={[s.input, { flex: 1, marginTop: 0, marginBottom: 0 }]}
                      />
                    )}
                    {radarSearchMode === "x" && (
                      <TextInput
                        value={xQuery}
                        onChangeText={setXQuery}
                        placeholder="Search recent public X posts"
                        placeholderTextColor={C.muted}
                        style={[s.input, { flex: 1, marginTop: 0, marginBottom: 0 }]}
                      />
                    )}
                    <Pressable
                      accessibilityRole="button"
                      disabled={
                        (radarSearchMode === "tokens" && crawlerBusy) ||
                        (radarSearchMode === "wallets" && walletBusy) ||
                        (radarSearchMode === "x" && xBusy)
                      }
                      onPress={() => {
                        if (radarSearchMode === "tokens") scanSpider();
                        else if (radarSearchMode === "wallets") analyzeWallet();
                        else searchX();
                      }}
                      style={({ pressed }) => [
                        s.ctaWrap,
                        pressed && { transform: [{ scale: 0.97 }] },
                        ((radarSearchMode === "tokens" && crawlerBusy) ||
                          (radarSearchMode === "wallets" && walletBusy) ||
                          (radarSearchMode === "x" && xBusy)) && { opacity: 0.5 },
                      ]}
                    >
                      <LinearGradient
                        colors={["#7C3AED", "#00D9F5"]}
                        start={{ x: 0, y: 0 }}
                        end={{ x: 1, y: 0 }}
                        style={s.ctaGrad}
                      >
                        <Text style={s.ctaText}>SEARCH</Text>
                      </LinearGradient>
                    </Pressable>
                  </View>
                  {radarSearchMode === "tokens" && (
                    <Text style={s.scanStatus}>{crawlerStatus}</Text>
                  )}
                  {radarSearchMode === "wallets" && (
                    <Text style={s.scanStatus}>
                      {walletStatus || "WALLET RESEARCH · PUBLIC SOLANA DATA"}
                    </Text>
                  )}
                  {radarSearchMode === "wallets" && walletData && (
                    <View style={s.resultBox}>
                      <Text style={s.mutedSmall}>
                        SOL balance · {Number(walletData.solBalance || 0).toFixed(4)} · Tokens ·{" "}
                        {walletData.tokenCount ?? "—"} · Value ·{" "}
                        {formatUsd(walletData.tokenPortfolioValueUsd)}
                      </Text>
                      <Pressable
                        accessibilityRole="button"
                        onPress={() => {
                          setWalletView("track");
                          setActiveTab("wallet");
                        }}
                        style={s.linkRow}
                      >
                        <Text style={s.linkText}>OPEN FULL WALLET RESEARCH →</Text>
                      </Pressable>
                    </View>
                  )}
                  {radarSearchMode === "x" && (
                    <>
                      <Text style={s.scanStatus}>
                        {xStatus || "X RESEARCH · IN-APP SEARCH"}
                      </Text>
                      {xPosts.slice(0, 5).map((p, i) => (
                        <View key={String(p.id || i)} style={s.resultBox}>
                          <Text style={s.feature}>
                            {String(p.text || p.title || "").slice(0, 180)}
                          </Text>
                          <Text style={s.mutedSmall}>
                            {p.source || "X"} · {p.createdAt || p.time || "time unavailable"}
                          </Text>
                        </View>
                      ))}
                    </>
                  )}
                  <View style={s.quickLinks}>
                    {[
                      ["SPIDER FEED", "home"],
                      ["X INTELLIGENCE", "twitter"],
                      ["GLOBAL SEARCH", "global"],
                    ].map(([label, key]) => (
                      <Pressable
                        key={key}
                        accessibilityRole="button"
                        onPress={() => setActiveTab(key)}
                        style={s.segPill}
                      >
                        <Text style={s.segPillText}>{label}</Text>
                      </Pressable>
                    ))}
                  </View>
                </View>
'''
rep('                <Text style={s.h2}>LIVE TOKEN MARKET</Text>\n',
    radar_bar + '                <Text style={s.h2}>LIVE TOKEN MARKET</Text>\n')

rep('''                  {[
                    ["gain", "GAINERS"],
                    ["loss", "LOSERS"],
                    ["new", "NEW"],
                  ].map(([mode, label]) => (
                    <Pressable
                      key={mode}
                      onPress={() => {
                        setMarketMode(mode);
                        setSelectedToken(null);
                        scanSpider(mode);
                      }}''',
'''                  {[
                    ["gain", "GAINERS"],
                    ["loss", "LOSERS"],
                    ["new", "NEW"],
                    ["scan", "SCAN"],
                  ].map(([mode, label]) => (
                    <Pressable
                      key={mode}
                      onPress={() => {
                        setSelectedToken(null);
                        if (mode === "scan") {
                          scanSpider();
                          return;
                        }
                        setMarketMode(mode);
                        scanSpider(mode);
                      }}''')

rep('''                    <View
                      style={{
                        width: "100%",
                        minWidth: 0,
                        minHeight: 116,
                        marginTop: 8,
                        borderRadius: 12,
                        backgroundColor: "#100d24",
                        borderWidth: 1,
                        borderColor: "#49377a",
                        padding: 7,
                        overflow: "hidden",
                      }}
                    >''',
'''                    <View style={s.chartTools}>
                      <Text style={s.mutedSmall}>ZOOM</Text>
                      <Pressable
                        accessibilityRole="button"
                        accessibilityLabel="Zoom out chart"
                        onPress={() => setChartZoom((z) => Math.max(5, z - 2))}
                        style={s.chartToolBtn}
                      >
                        <Text style={s.chartToolText}>−</Text>
                      </Pressable>
                      <Pressable
                        accessibilityRole="button"
                        accessibilityLabel="Zoom in chart"
                        onPress={() => setChartZoom((z) => Math.min(18, z + 2))}
                        style={s.chartToolBtn}
                      >
                        <Text style={s.chartToolText}>+</Text>
                      </Pressable>
                      <Text style={s.mutedSmall}>SCROLL ↔</Text>
                    </View>
                    <View
                      style={{
                        width: "100%",
                        minWidth: 0,
                        minHeight: 116,
                        marginTop: 6,
                        borderRadius: 12,
                        backgroundColor: "#0E0E16",
                        borderWidth: 1,
                        borderColor: "#1F1F2E",
                        padding: 7,
                        overflow: "hidden",
                      }}
                    >''')
rep('''                        <View
                          style={{
                            height: 116,
                            flexDirection: "row",
                            alignItems: "stretch",
                            justifyContent: "space-between",
                            overflow: "hidden",
                            borderRadius: 8,
                            backgroundColor: "#100d24",
                            paddingHorizontal: 5,
                          }}
                        >
                          {chartCandles.slice(-48).map((c, i, visible) => {''',
'''                        <ScrollView
                          horizontal
                          nestedScrollEnabled={true}
                          showsHorizontalScrollIndicator={true}
                          style={{ height: 116 }}
                          contentContainerStyle={{
                            alignItems: "stretch",
                            paddingHorizontal: 5,
                          }}
                        >
                          {chartCandles.map((c, i, visible) => {''')
rep('''                              <View
                                key={String(c.time || i)}
                                style={{
                                  flex: 1,
                                  position: "relative",
                                  height: 110,
                                }}
                              >''',
'''                              <View
                                key={String(c.time || i)}
                                style={{
                                  width: chartZoom * 2.4,
                                  position: "relative",
                                  height: 110,
                                }}
                              >''')
chart_close_old = '''                              </View>
                            );
                          })}
                        </View>
                      )}
                    </View>'''
chart_close_new = '''                              </View>
                            );
                          })}
                        </ScrollView>
                      )}
                    </View>'''
idx = src.find(chart_close_old)
if idx < 0:
    raise SystemExit("chart close anchor missing")
src = src[:idx] + chart_close_new + src[idx + len(chart_close_old):]

rep('''              <View style={s.statusPanel}>
                <Text style={s.statusEyebrow}>SIGNAL ENGINE</Text>
                <Text style={s.statusTitle}>
                  {paid ? "LIVE SCAN AVAILABLE" : "PREMIUM LOCKED"}
                </Text>''',
'''              <View
                style={[
                  s.statusPanel,
                  !paid && { borderColor: "#F59E0B" },
                ]}
              >
                <Text style={s.statusEyebrow}>SIGNAL ENGINE</Text>
                <Text style={[s.statusTitle, !paid && { color: "#F59E0B" }]}>
                  {paid ? "LIVE SCAN AVAILABLE" : "PREMIUM LOCKED"}
                </Text>''')

rep('''              <Text style={s.h2}>Automatic Trading</Text>
              <Text style={s.muted}>
                You control your own risk settings. Choose the maximum amount
                per trade, how many positions can be open at once, and your
                daily loss stop.
              </Text>''',
'''              <Text style={s.h2}>Automatic Trading</Text>
              <Text style={s.muted}>
                You control your own risk settings. Choose the maximum amount
                per trade, how many positions can be open at once, and your
                daily loss stop.
              </Text>
              <View
                style={[
                  s.armBanner,
                  spiderAutomation ? s.armBannerOn : s.armBannerOff,
                ]}
              >
                <Text
                  style={[
                    s.armTitle,
                    { color: spiderAutomation ? "#00F5A0" : "#64748B" },
                  ]}
                >
                  {spiderAutomation ? "⚡ ARMED" : "DISARMED"}
                </Text>
                <Text style={s.mutedSmall}>
                  {spiderAutomation
                    ? "Backend reports that Spider Wallet automation is enabled. Risk limits, worker health and premium access are enforced server-side."
                    : "Automation is off. Enabling needs premium access, a running background worker, a managed Spider Wallet and your explicit confirmation."}
                </Text>
              </View>''')

rep('''          {activeTab === "wallet" && (
            <>
              <View style={s.hero}>
                <Text style={s.h2}>WALLET SEARCHER</Text>''',
'''          {activeTab === "wallet" && (
            <View style={s.hero}>
              <Text style={s.h2}>WALLET</Text>
              <Text style={s.muted}>
                My Spider Wallet is the managed wallet for automated trading. It
                is not Phantom. Spy / Track Wallet researches any public wallet,
                and Phantom stays separate for manual user-approved trading.
              </Text>
              <View style={s.segmentRow}>
                <Pressable
                  accessibilityRole="button"
                  onPress={() => setWalletView("mine")}
                  style={[s.segPill, walletView === "mine" && s.segPillActive]}
                >
                  <Text
                    style={[
                      s.segPillText,
                      walletView === "mine" && s.segPillTextActive,
                    ]}
                  >
                    MY SPIDER WALLET
                  </Text>
                </Pressable>
                <Pressable
                  accessibilityRole="button"
                  onPress={() => setWalletView("track")}
                  style={[s.segPill, walletView === "track" && s.segPillActive]}
                >
                  <Text
                    style={[
                      s.segPillText,
                      walletView === "track" && s.segPillTextActive,
                    ]}
                  >
                    SPY / TRACK WALLET
                  </Text>
                </Pressable>
              </View>
            </View>
          )}
          {activeTab === "wallet" && walletView === "mine" && (
            <View style={s.hero}>
              <Text style={s.h2}>MY SPIDER WALLET</Text>
              <Text style={s.statusTitle}>
                {spiderWallet
                  ? "SPIDER WALLET READY"
                  : "NO SPIDER WALLET CREATED"}
              </Text>
              <Text style={s.mutedSmall}>
                Managed wallet for automated trading only. Private keys and seed
                phrases never appear in this app.
              </Text>
              {spiderWallet ? (
                <>
                  <Text style={s.section}>WALLET ADDRESS</Text>
                  <Text selectable style={[s.feature, { fontSize: 12 }]}>
                    {spiderWallet.address}
                  </Text>
                  <Text style={s.section}>BALANCE</Text>
                  <Text style={[s.walletStatValue, { fontSize: 22 }]}>
                    {spiderWallet.balance_sol == null
                      ? "BALANCE UNAVAILABLE"
                      : Number(spiderWallet.balance_sol).toFixed(5) + " SOL"}
                  </Text>
                  <Text style={s.section}>24-HOUR P/L</Text>
                  <Text style={s.mutedSmall}>
                    The current backend response does not include a verified
                    24-hour P/L for this wallet. HUNTX does not estimate or
                    fabricate it here. Confirmed trade history is listed in
                    AUTO.
                  </Text>
                  <Text style={s.scanStatus}>{spiderWalletStatus}</Text>
                  <Pressable
                    onPress={() => loadSpiderWallet()}
                    style={[s.button, { marginTop: 12 }]}
                  >
                    <Text style={s.btnText}>REFRESH WALLET</Text>
                  </Pressable>
                  <Pressable
                    onPress={() => setActiveTab("auto")}
                    style={[s.button, { marginTop: 8 }]}
                  >
                    <Text style={s.btnText}>MANAGE AND FUND IN AUTO</Text>
                  </Pressable>
                </>
              ) : (
                <>
                  <Text style={s.scanStatus}>{spiderWalletStatus}</Text>
                  <Pressable
                    onPress={() => setActiveTab("auto")}
                    style={s.button}
                  >
                    <Text style={s.btnText}>CREATE IN AUTO</Text>
                  </Pressable>
                </>
              )}
              {!authToken && (
                <Text style={s.mutedSmall}>
                  Sign in to load or provision your Spider Wallet.
                </Text>
              )}
            </View>
          )}
          {activeTab === "wallet" && walletView === "track" && (
            <>
              <View style={s.hero}>
                <Text style={s.h2}>SPY / TRACK WALLET</Text>''')

rep('          {activeTab === "account" && (\n',
'''          {activeTab === "alerts" && (
            <View style={s.hero}>
              <Text style={s.h2}>ALERTS</Text>
              <View style={s.statusPanel}>
                <Text style={s.statusEyebrow}>NOTIFICATIONS</Text>
                <Text style={s.statusTitle}>
                  {notificationsEnabled ? "ALERTS ENABLED" : "ALERTS OFF"}
                </Text>
                <Text style={s.mutedSmall}>{notificationStatus}</Text>
                <Pressable
                  style={s.button}
                  onPress={enableNotifications}
                >
                  <Text style={s.btnText}>
                    {notificationsEnabled
                      ? "REFRESH REMOTE REGISTRATION"
                      : "ENABLE NOTIFICATIONS"}
                  </Text>
                </Pressable>
              </View>
              <View style={s.statusPanel}>
                <Text style={s.statusEyebrow}>
                  TRIAL SIGNAL SLOTS · 10:00 AM + 7:00 PM LOCAL TIME
                </Text>
                <Text style={s.mutedSmall}>{trialSignalStatus}</Text>
                {(trialRecommendations || []).map((item) => (
                  <View
                    key={item.slot}
                    style={{
                      paddingVertical: 8,
                      borderBottomWidth: 1,
                      borderBottomColor: "#1F1F2E",
                    }}
                  >
                    <Text style={s.feature}>
                      {item.slot} ·{" "}
                      {item.signal?.symbol || "No qualifying signal"}
                    </Text>
                    <Text style={s.mutedSmall}>
                      {item.signal
                        ? String(item.signal.setup || "").replace("_", " ") +
                          " · " +
                          String(item.signal.timeframe || "1h")
                        : "No verified high-priority setup was available at the last check."}
                    </Text>
                  </View>
                ))}
              </View>
              <View style={s.statusPanel}>
                <Text style={s.statusEyebrow}>SUBSCRIPTION</Text>
                <Text style={s.mutedSmall}>{billingStatus}</Text>
              </View>
            </View>
          )}
          {activeTab === "account" && (
''')

nav_start = src.find('      <View style={s.bottomNav}>')
nav_end_marker = '''      </View>
    </SafeAreaView>
  );
}

class StartupErrorBoundary'''
nav_end = src.find(nav_end_marker, nav_start)
if nav_start < 0 or nav_end < 0:
    raise SystemExit("nav block anchors missing")
new_nav = '''      <View style={s.navWrap} pointerEvents="box-none">
        <View style={s.bottomNav}>
          {[
            {
              key: "radar",
              target: "market",
              match: ["home", "market", "twitter", "global"],
              label: "RADAR",
              glyph: "◉",
            },
            {
              key: "signals",
              target: "signals",
              match: ["signals"],
              label: "SIGNALS",
              glyph: "⌁",
            },
            {
              key: "auto",
              target: "auto",
              match: ["auto"],
              label: "AUTO",
              glyph: "⚡",
              center: true,
            },
            {
              key: "assistant",
              target: "assistant",
              match: ["assistant"],
              label: "SPIDER AI",
              glyph: "✧",
            },
            {
              key: "wallet",
              target: "wallet",
              match: ["wallet"],
              label: "WALLET",
              glyph: "◈",
            },
          ].map((tab) => {
            const active = tab.match.includes(activeTab);
            return (
              <Pressable
                key={tab.key}
                accessibilityRole="tab"
                accessibilityLabel={tab.label}
                accessibilityState={{ selected: active }}
                onPress={() => {
                  setActiveTab(tab.target);
                  if (tab.target !== "market") setSelectedToken(null);
                  if (tab.target === "wallet") setWalletView("track");
                }}
                style={({ pressed }) => [
                  s.navItem,
                  tab.center && s.navItemCenter,
                  active && s.navItemActive,
                  pressed && { transform: [{ scale: 0.97 }] },
                ]}
              >
                <Text
                  style={[
                    s.navGlyph,
                    tab.center && s.navGlyphCenter,
                    active && s.navTextActive,
                  ]}
                >
                  {tab.glyph}
                </Text>
                <Text
                  numberOfLines={1}
                  style={[s.navLabel, active && s.navTextActive]}
                >
                  {tab.label}
                </Text>
              </Pressable>
            );
          })}
        </View>
'''
src = src[:nav_start] + new_nav + src[nav_end:]

rep('"$" + maxTradeUsd.toFixed(2)', 'formatUsd(maxTradeUsd)')
rep('"$" + Number(t.estimatedValueUsd).toFixed(2)', 'formatUsd(t.estimatedValueUsd)')
rep('"$" + Number(selectedTrade.pnl_usd).toFixed(2)', 'formatUsd(selectedTrade.pnl_usd)')

rep('const s = StyleSheet.create({\n', '''const s = StyleSheet.create({
  topHeader: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    marginBottom: 4,
  },
  headerIcons: { flexDirection: "row", gap: 8 },
  iconBtn: {
    width: 48,
    minHeight: 44,
    borderRadius: 14,
    borderWidth: 1,
    borderColor: "#1F1F2E",
    backgroundColor: "#0E0E16",
    alignItems: "center",
    justifyContent: "center",
    paddingVertical: 4,
  },
  iconBtnActive: { borderColor: "#00D9F5" },
  iconGlyph: { color: "#00D9F5", fontSize: 15, fontWeight: "900" },
  iconLabel: { color: "#64748B", fontSize: 7, fontWeight: "900", letterSpacing: 0.4 },
  radarBar: { marginBottom: 8 },
  segmentRow: { flexDirection: "row", flexWrap: "wrap", gap: 6, marginTop: 8, marginBottom: 4 },
  segPill: {
    minHeight: 32,
    paddingHorizontal: 12,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: "#1F1F2E",
    backgroundColor: "#141420",
    alignItems: "center",
    justifyContent: "center",
  },
  segPillActive: { borderColor: "#00D9F5", backgroundColor: "#0E0E16" },
  segPillText: { color: "#64748B", fontSize: 10, fontWeight: "900", letterSpacing: 0.6 },
  segPillTextActive: { color: "#F8FAFC" },
  quickLinks: { flexDirection: "row", flexWrap: "wrap", gap: 6, marginTop: 8 },
  ctaWrap: { minHeight: 44, borderRadius: 12, overflow: "hidden", justifyContent: "center" },
  ctaGrad: {
    minHeight: 44,
    paddingHorizontal: 16,
    borderRadius: 12,
    alignItems: "center",
    justifyContent: "center",
  },
  ctaText: { color: "#F8FAFC", fontSize: 12, fontWeight: "900", letterSpacing: 0.8 },
  resultBox: {
    marginTop: 8,
    padding: 10,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: "#1F1F2E",
    backgroundColor: "#0E0E16",
  },
  linkRow: { minHeight: 32, justifyContent: "center" },
  linkText: { color: "#00D9F5", fontSize: 10, fontWeight: "900" },
  chartTools: { flexDirection: "row", alignItems: "center", gap: 8, marginTop: 8 },
  chartToolBtn: {
    width: 34,
    height: 34,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: "#1F1F2E",
    backgroundColor: "#141420",
    alignItems: "center",
    justifyContent: "center",
  },
  chartToolText: { color: "#F8FAFC", fontSize: 16, fontWeight: "900" },
  armBanner: {
    marginTop: 12,
    padding: 12,
    borderRadius: 14,
    borderWidth: 1,
    borderColor: "#1F1F2E",
    backgroundColor: "#0E0E16",
  },
  armBannerOn: { borderColor: "#00F5A0" },
  armBannerOff: { borderColor: "#1F1F2E" },
  armTitle: { fontSize: 20, fontWeight: "900", letterSpacing: 2 },
  navWrap: {
    position: "absolute",
    left: 0,
    right: 0,
    bottom: 0,
    paddingHorizontal: 12,
    paddingBottom: Platform.OS === "ios" ? 20 : 10,
  },
''')

def sub_style(name, new_body):
    global src
    pat = re.compile(r"  " + name + r": \{[^}]*\},\n")
    if not pat.search(src):
        raise SystemExit("style not found: " + name)
    src = pat.sub(new_body, src, count=1)

sub_style("bottomNav", '''  bottomNav: {
    minHeight: 64,
    height: 64,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-around",
    backgroundColor: "#0E0E16",
    borderWidth: 1,
    borderColor: "#1F1F2E",
    borderRadius: 22,
    paddingHorizontal: 6,
    shadowColor: "#00D9F5",
    shadowOpacity: 0.18,
    shadowRadius: 18,
    elevation: 12,
  },
''')
sub_style("navItem", '''  navItem: {
    flex: 1,
    minWidth: 0,
    height: 52,
    alignItems: "center",
    justifyContent: "center",
    gap: 2,
    borderRadius: 16,
    marginHorizontal: 1,
  },
  navItemCenter: {
    marginTop: -26,
    height: 62,
    flex: 0.95,
    borderRadius: 22,
    backgroundColor: "#141420",
    borderWidth: 1,
    borderColor: "#00D9F5",
    shadowColor: "#00D9F5",
    shadowOpacity: 0.55,
    shadowRadius: 16,
    elevation: 14,
  },
''')
sub_style("navItemActive", '''  navItemActive: {
    backgroundColor: "#141420",
    borderWidth: 1,
    borderColor: "#7C3AED",
  },
''')
sub_style("navGlyph", '''  navGlyph: { color: "#64748B", fontSize: 16, fontWeight: "900" },
  navGlyphCenter: { color: "#00D9F5", fontSize: 22 },
''')
sub_style("navLabel", '''  navLabel: {
    color: "#64748B",
    fontSize: 8,
    fontWeight: "900",
    letterSpacing: 0.3,
  },
''')
sub_style("navTextActive", '  navTextActive: { color: "#F8FAFC" },\n')
sub_style("button", '''  button: {
    minHeight: 44,
    backgroundColor: "#7C3AED",
    borderColor: "#00D9F5",
    borderWidth: 1,
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderRadius: 12,
    alignItems: "center",
    justifyContent: "center",
    marginTop: 20,
    shadowColor: "#7C3AED",
    shadowOpacity: 0.35,
    shadowRadius: 12,
    elevation: 4,
  },
''')
rep('  pad: { padding: 16, paddingBottom: 40, width: "100%", alignSelf: "stretch" },',
    '  pad: { padding: 16, paddingBottom: 130, width: "100%", alignSelf: "stretch" },')
src = src.replace('  walletStatValue: { color: "#dffaff", fontSize: 18, fontWeight: "900" },',
                  '  walletStatValue: { color: "#F8FAFC", fontSize: 18, fontWeight: "900", fontVariant: ["tabular-nums"] },')
src = src.replace('  feature: { color: "#e8f1fa", fontWeight: "600", flex: 1 },',
                  '  feature: { color: "#F8FAFC", fontWeight: "600", flex: 1, fontVariant: ["tabular-nums"] },')

palette = {
    "#070817": "#06060A", "#030711": "#06060A", "#020307": "#06060A", "#040d18": "#06060A",
    "#100d24": "#0E0E16", "#06101d": "#0E0E16", "#071827": "#0E0E16", "#07101f": "#0E0E16",
    "#0b0a1c": "#0E0E16", "#0b1724": "#141420", "#16103b": "#141420", "#102e4a": "#141420",
    "#111b31": "#141420", "#21141a": "#0E0E16", "#173d4c": "#141420", "#301a32": "#141420",
    "#49377a": "#1F1F2E", "#38285f": "#1F1F2E", "#302449": "#1F1F2E", "#24435a": "#1F1F2E",
    "#29415a": "#1F1F2E", "#1b354a": "#1F1F2E", "#172d40": "#1F1F2E", "#16344b": "#1F1F2E",
    "#18243a": "#1F1F2E", "#33264f": "#1F1F2E", "#153b55": "#1F1F2E",
    "#9b72ff": "#7C3AED", "#7c5ce7": "#7C3AED", "#8c69ff": "#7C3AED", "#8b5cf6": "#7C3AED",
    "#a78bfa": "#7C3AED", "#35245d": "#7C3AED", "#33245a": "#7C3AED", "#241842": "#141420",
    "#bda4ff": "#00D9F5", "#b8d8ff": "#00D9F5", "#55dfff": "#00D9F5", "#58d8eb": "#00D9F5",
    "#77e8ff": "#00D9F5", "#78eaff": "#00D9F5", "#83efff": "#00D9F5",
    "#9AEAFF": "#00D9F5", "#65e5ff": "#00D9F5", "#b9a5ff": "#00D9F5", "#22d3ee": "#00D9F5",
    "#00d9ff": "#00D9F5", "#4cc9f0": "#00D9F5", "#f02ad8": "#00D9F5", "#44dfff": "#00D9F5",
    "#dffaff": "#F8FAFC", "#d9f6ff": "#F8FAFC", "#e9faff": "#F8FAFC", "#c9f9ff": "#F8FAFC",
    "#d6f5ff": "#F8FAFC", "#eaf8ff": "#F8FAFC", "#f4fbff": "#F8FAFC", "#e8f1fa": "#F8FAFC",
    "#e9dcff": "#F8FAFC", "#e8faff": "#F8FAFC", "#fff": "#F8FAFC", "#ffffff": "#F8FAFC",
    "#00e6a0": "#00F5A0", "#00e68a": "#00F5A0",
    "#ff6680": "#FF3B6B", "#ff5575": "#FF3B6B", "#ff315d": "#FF3B6B", "#ff3975": "#FF3B6B",
    "#ff5d85": "#FF3B6B",
    "#ffc16a": "#F59E0B", "#ffcc66": "#F59E0B",
    "#68839a": "#64748B", "#7894aa": "#64748B", "#7891a9": "#64748B", "#7b9bb2": "#64748B",
    "#637b91": "#64748B", "#6c91a9": "#64748B", "#9bb5c8": "#64748B", "#9bb0c4": "#64748B",
    "#7f98ad": "#64748B", "#9bb8d6": "#64748B",
}
for old_color, new_color in sorted(palette.items(), key=lambda kv: -len(kv[0])):
    src = src.replace(old_color, new_color)
pathlib.Path("mobile/App.js").write_text(src)
print("updated mobile/App.js")

# 2. backend/app/main.py
main = pathlib.Path("backend/app/main.py")
m = main.read_text()
m = rep("from app.wallet import router as wallet_router",
        "from app.wallet import router as wallet_router\nfrom app.money import format_usd, parse_usd", src_text=m)
m = rep("    max_trade_usd=mapped_column(Float,nullable=False,default=2.0)",
        "    max_trade_usd=mapped_column(Float,nullable=False,default=200.0)", src_text=m)
m = rep('''def _risk_payload(policy):
    return {"max_trade_usd":policy.max_trade_usd,"max_open_positions":policy.max_open_positions,
            "daily_loss_limit_usd":policy.daily_loss_limit_usd,"daily_profit_target_usd":policy.daily_profit_target_usd,
            "updated_at":policy.updated_at.isoformat() if policy.updated_at else None}''',
'''def _risk_payload(policy):
    return {"max_trade_usd":policy.max_trade_usd,"max_open_positions":policy.max_open_positions,
            "daily_loss_limit_usd":policy.daily_loss_limit_usd,"daily_profit_target_usd":policy.daily_profit_target_usd,
            "unit":"USD",
            "display":{"max_trade":format_usd(policy.max_trade_usd),"daily_loss_limit":format_usd(policy.daily_loss_limit_usd),"daily_profit_target":format_usd(policy.daily_profit_target_usd)},
            "updated_at":policy.updated_at.isoformat() if policy.updated_at else None}''', src_text=m)
m = rep('''        if not policy:
            return {"ok":True,"configured":False,"settings":{"max_trade_usd":2.0,"max_open_positions":3,"daily_loss_limit_usd":10.0,"daily_profit_target_usd":20.0}}''',
'''        if not policy:
            return {"ok":True,"configured":False,"unit":"USD","settings":{"max_trade_usd":200.0,"max_open_positions":3,"daily_loss_limit_usd":10.0,"daily_profit_target_usd":20.0,"unit":"USD","display":{"max_trade":format_usd(200.0),"daily_loss_limit":format_usd(10.0),"daily_profit_target":format_usd(20.0)}}}''', src_text=m)
m = rep('''        max_trade=float(payload.get("max_trade_usd"))
        max_positions=int(payload.get("max_open_positions"))
        loss_limit=float(payload.get("daily_loss_limit_usd"))
        profit_target=float(payload.get("daily_profit_target_usd"))''',
'''        max_trade=parse_usd(payload.get("max_trade_usd"))
        max_positions=int(payload.get("max_open_positions"))
        loss_limit=parse_usd(payload.get("daily_loss_limit_usd"))
        profit_target=parse_usd(payload.get("daily_profit_target_usd"))''', src_text=m)
m = rep('''        return {"ok":True,"settings":_risk_payload(policy)}

@app.get("/me/trading/check")''',
'''        return {"ok":True,"unit":"USD","settings":_risk_payload(policy)}

@app.get("/me/trading/check")''', src_text=m)
main.write_text(m)
print("updated backend/app/main.py")

# 3. mobile/package.json
pkg_path = pathlib.Path("mobile/package.json")
pkg = json.loads(pkg_path.read_text())
pkg["scripts"]["check:currency"] = "node scripts/check-currency.js"
pkg["dependencies"]["expo-linear-gradient"] = "~13.0.1"
pkg["dependencies"] = dict(sorted(pkg["dependencies"].items()))
pkg_path.write_text(json.dumps(pkg, indent=2) + "\n")
print("updated mobile/package.json")

# 4. web/index.html palette
web = pathlib.Path("web/index.html")
h = web.read_text()
h = rep('<meta name="theme-color" content="#020610">', '<meta name="theme-color" content="#06060A">', src_text=h)
css_override = '''</style><style id="huntx-palette">
:root{--bg:#06060A;--panel:#0E0E16;--line:#1F1F2E;--cyan:#00D9F5;--purple:#7C3AED;--text:#F8FAFC;--muted:#64748B;--green:#00F5A0;--red:#FF3B6B;--amber:#F59E0B}
body{background:#06060A!important;color:#F8FAFC}
body:before{background:radial-gradient(ellipse at 50% 30%,#0E0E16 0,transparent 50%),linear-gradient(#06060A,#06060A)!important}
.sidebar{background:#0E0E16f2!important;border-right:1px solid #1F1F2E!important}
.brandmark{filter:drop-shadow(0 0 8px #00D9F566)!important}
.brandname span{color:#00D9F5!important}
.tag,.sidefoot{color:#64748B!important}
.nav{color:#94a3b8!important;border-radius:12px!important;min-height:44px}
.nav.active{background:#141420!important;border-color:#7C3AED!important;color:#F8FAFC!important}
.nav .pro{background:#F59E0B!important;color:#06060A!important}
.panel,.hero,.quick>div,.stat,.premiumbar{background:#0E0E16!important;border-color:#1F1F2E!important}
.pill.premium{color:#F59E0B!important;border-color:#F59E0B66!important}
.circle{background:#141420!important;border-color:#1F1F2E!important;color:#00D9F5!important}
.cta,button.moduleBtn,.premiumbar .cta{min-height:44px!important;border-radius:12px!important;background:linear-gradient(90deg,#7C3AED,#00D9F5)!important;color:#F8FAFC!important;border:0!important;font-weight:900}
.cta:active,button.moduleBtn:active{transform:scale(.97)}
.marketFilter{border-radius:16px!important;min-height:32px!important}
.stat b,.coinname,.coinprice,.bp{font-variant-numeric:tabular-nums!important}
.stat b{color:#F8FAFC!important}
input,select{background:#141420!important;border-color:#1F1F2E!important;color:#F8FAFC!important}
.bubbleLoading{background:#0E0E16!important;border-color:#1F1F2E!important;color:#F8FAFC!important}
</style></head><body>'''
h = rep("</style></head><body>", css_override.replace("\n", ""), src_text=h)
web.write_text(h)
print("updated web/index.html")

# 5. README.md
readme = pathlib.Path("README.md")
text = readme.read_text()
addition = """

## 2026-12-25 redesign and canonical money unit

- Five-tab floating dark-glass navigation: RADAR, SIGNALS, AUTO (elevated ⚡), SPIDER AI, WALLET. ACCOUNT and ALERTS moved to top-right header icons.
- HUNTX design tokens applied to the mobile app and web preview: `#06060A` background, `#0E0E16` cards, `#141420` inputs, `#1F1F2E` borders, `#00D9F5` cyan, `#7C3AED` violet, `#00F5A0` profit, `#FF3B6B` loss, `#F59E0B` warning, `#F8FAFC` text, `#64748B` muted.
- RADAR now has in-app TOKENS / WALLETS / X POSTS research search, GAINERS / LOSERS / NEW / SCAN sections, a custom candlestick chart with zoom and horizontal scrolling, and quick links to the original spider feed, X research and global search.
- AUTO shows a backend-driven ARMED / DISARMED banner, a 2×2 risk settings area and the separate managed Spider Wallet. Automation stays off by default.
- WALLET separates MY SPIDER WALLET from SPY / TRACK WALLET. Phantom remains the separate manual user-approved wallet.
- SIGNALS shows the amber PREMIUM LOCKED state when the account is not entitled.
- Money unit: every `*_usd` value is USD in dollars (`200` = `$200.00`). The backend helper is `backend/app/money.py`; the mobile helper is `mobile/currency.js`. Tests: `backend/tests/test_money.py`, `npm run check:currency`.
- The original spider crawler (`web/spider-crawler.html`, `mobile/crawlerHtml.js`) is byte-for-byte unchanged.
- Buyer setup: see `.env.example` and [Buyer Configuration Guide](docs/BUYER_CONFIGURATION_GUIDE.md).
"""
if "## 2026-12-25 redesign" not in text:
    readme.write_text(text.rstrip() + addition)
print("updated README.md")
print("APPLY OK")
