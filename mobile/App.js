import "./setupPolyfill";
import { Buffer } from "buffer";
import * as ExpoLinking from "expo-linking";
import Constants from "expo-constants";
import { PhantomProvider, usePhantom } from "@phantom/react-native-wallet-sdk";
import { VersionedTransaction } from "@solana/web3.js";
import React, { useState, useEffect, useRef } from "react";
import {
  SafeAreaView,
  ScrollView,
  View,
  Text,
  Image,
  Pressable,
  TextInput,
  Linking,
  BackHandler,
  StyleSheet,
  Animated,
  Easing,
  Modal,
  Alert,
  Share,
} from "react-native";
import AsyncStorage from "@react-native-async-storage/async-storage";
import * as SecureStore from "expo-secure-store";
import * as Notifications from "expo-notifications";
import * as Speech from "expo-speech";
import { AppState, Platform } from "react-native";
import { WebView } from "react-native-webview";
import CRAWLER_HTML from "./crawlerHtml";
import { LinearGradient } from "expo-linear-gradient";
import { formatUsd } from "./currency";

const C = {
  bg: "#06060A",
  card: "#0E0E16",
  input: "#141420",
  border: "#1F1F2E",
  cyan: "#00D9F5",
  violet: "#7C3AED",
  profit: "#00F5A0",
  loss: "#FF3B6B",
  warning: "#F59E0B",
  text: "#F8FAFC",
  muted: "#64748B",
};

const API_BASE = (
  process.env.EXPO_PUBLIC_API_BASE || "https://huntx-ai-api.onrender.com"
).replace(/\/+$/, "");
const AUTH_URL =
  process.env.EXPO_PUBLIC_AUTH_URL ||
  "https://huntx-ai-visual-preview.onrender.com/auth.html";
const EVM_TRADE_URL = (
  process.env.EXPO_PUBLIC_EVM_TRADE_URL || API_BASE + "/evm-trade.html"
).trim();
const TEST_MODE = process.env.EXPO_PUBLIC_TEST_MODE === "true";

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowAlert: true,
    shouldPlaySound: true,
    shouldSetBadge: false,
  }),
});

const standard = [
  "AI Spider Search Engine",
  "Meme Coin Discovery",
  "Wallet Analysis",
  "Token Research",
  "Market Intelligence",
  "Portfolio Tools",
];
const premium = [
  "Trading Signals",
  "Automatic Trading",
  "Advanced Trading",
  "Premium Analytics",
  "HUNTX AI Assistant with Voice Replies",
];
const nodes = [
  { x: 9, y: 24 },
  { x: 25, y: 70 },
  { x: 42, y: 24 },
  { x: 59, y: 70 },
  { x: 76, y: 24 },
  { x: 92, y: 70 },
];
const featuredCoins = [
  {
    symbol: "SHIB",
    logo: "https://assets.coingecko.com/coins/images/11939/large/shiba.png",
  },
  {
    symbol: "DOGE",
    logo: "https://assets.coingecko.com/coins/images/5/large/dogecoin.png",
  },
  {
    symbol: "FLOKI",
    logo: "https://assets.coingecko.com/coins/images/16746/large/PNG_image.png",
  },
  {
    symbol: "PEPE",
    logo: "https://assets.coingecko.com/coins/images/29850/large/pepe-token.jpeg",
  },
  {
    symbol: "BONK",
    logo: "https://assets.coingecko.com/coins/images/28600/large/bonk.jpg",
  },
  {
    symbol: "WIF",
    logo: "https://assets.coingecko.com/coins/images/33566/large/dogwifhat.jpg",
  },
];

const SOL_MINT_PATTERN = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;
const WRAPPED_SOL_MINT = "So11111111111111111111111111111111111111112";
function extractSolanaMints(text) {
  const found = String(text || "").match(/[1-9A-HJ-NP-Za-km-z]{32,44}/g) || [];
  return [...new Set(found)]
    .filter((m) => SOL_MINT_PATTERN.test(m) && m !== WRAPPED_SOL_MINT)
    .slice(0, 4);
}
function candleTimeMs(value) {
  if (value == null) return NaN;
  if (typeof value === "number") return value < 1e12 ? value * 1000 : value;
  const parsed = Date.parse(String(value));
  return Number.isFinite(parsed) ? parsed : NaN;
}

function BrandLogo() {
  return (
    <View style={s.brandRow}>
      <Image
        source={require("./assets/huntx-icon.png")}
        style={s.appMark}
        resizeMode="contain"
      />
      <Text style={s.logo}>
        HUNTX <Text style={{ color: "#00D9F5" }}>AI</Text>
      </Text>
    </View>
  );
}

function Spider3D() {
  const gait = useRef(new Animated.Value(0)).current;
  useEffect(() => {
    const walk = Animated.loop(
      Animated.sequence([
        Animated.timing(gait, {
          toValue: 1,
          duration: 360,
          easing: Easing.linear,
          useNativeDriver: true,
        }),
        Animated.timing(gait, {
          toValue: 0,
          duration: 360,
          easing: Easing.linear,
          useNativeDriver: true,
        }),
      ]),
    );
    walk.start();
    return () => walk.stop();
  }, [gait]);

  const legAngles = [-154, -116, -66, -26, 26, 66, 116, 154];
  return (
    <Animated.View style={spider.container}>
      {legAngles.map((angle, i) => {
        const reverse = i % 2 === 0;
        const swing = gait.interpolate({
          inputRange: [0, 0.5, 1],
          outputRange: reverse
            ? ["-13deg", "13deg", "-13deg"]
            : ["13deg", "-13deg", "13deg"],
        });
        const knee = gait.interpolate({
          inputRange: [0, 0.5, 1],
          outputRange: reverse
            ? ["24deg", "43deg", "24deg"]
            : ["43deg", "24deg", "43deg"],
        });
        return (
          <Animated.View
            key={i}
            style={[
              spider.legAssembly,
              { transform: [{ rotate: angle + "deg" }, { rotate: swing }] },
            ]}
          >
            <View style={spider.upperLeg} />
            <View style={spider.kneeJoint} />
            <Animated.View
              style={[spider.lowerLeg, { transform: [{ rotate: knee }] }]}
            />
            <View style={spider.foot} />
          </Animated.View>
        );
      })}
      <Animated.View
        style={[
          spider.body,
          {
            transform: [
              {
                translateY: gait.interpolate({
                  inputRange: [0, 0.5, 1],
                  outputRange: [0, -2, 0],
                }),
              },
              {
                rotate: gait.interpolate({
                  inputRange: [0, 0.5, 1],
                  outputRange: ["-3deg", "3deg", "-3deg"],
                }),
              },
            ],
          },
        ]}
      >
        <View style={spider.abdomenOuter}>
          <View style={spider.abdomenInner} />
          <View style={spider.hourglassTop} />
          <View style={spider.hourglassBottom} />
          <View style={spider.abdomenGlint} />
        </View>
        <View style={spider.waist} />
        <View style={spider.head}>
          <View style={spider.headShine} />
          <View style={spider.eyeRow}>
            <View style={spider.eye} />
            <View style={spider.eye} />
          </View>
        </View>
        <View style={spider.cheliceraLeft} />
        <View style={spider.cheliceraRight} />
      </Animated.View>
      <View style={spider.shadow} />
    </Animated.View>
  );
}

function SpiderRadar({
  tokens = [],
  records = null,
  mode = "token",
  height = 300,
  status = "",
  busy = false,
}) {
  // The original crawler (web/spider-crawler.html) is embedded in the app bundle via crawlerHtml.js,
  // so the installed APK never depends on a remote page or a stale WebView cache.
  const webRef = useRef(null);
  const [loaded, setLoaded] = useState(false);
  const feed = Array.isArray(records) ? records : tokens;
  const payload = JSON.stringify(feed.slice(0, 100))
    .replace(/</g, "\\u003c")
    .replace(/\u2028|\u2029/g, "");
  const isError =
    /error|unavailable|failed|timed out|not configured|ended|required/i.test(
      status || "",
    );
  const label = busy ? "SEARCHING LIVE SOURCES…" : status || "";
  const sendFeed = () =>
    webRef.current?.injectJavaScript(
      `if(window.huntxSetStatus){window.huntxSetStatus(${JSON.stringify(label)},${isError && !busy});}if(window.huntxSetDiscoveries){window.huntxSetDiscoveries(${payload},${JSON.stringify(mode)});}true;`,
    );
  useEffect(() => {
    if (loaded) sendFeed();
  }, [loaded, records, tokens, mode, status, busy]);
  return (
    <View
      style={{
        height,
        width: "100%",
        overflow: "hidden",
        borderRadius: 14,
        backgroundColor: "#000",
        borderWidth: 1,
        borderColor: "#1F1F2E",
      }}
    >
      <WebView
        ref={webRef}
        source={{ html: CRAWLER_HTML, baseUrl: "about:blank" }}
        style={{ backgroundColor: "#000" }}
        javaScriptEnabled
        domStorageEnabled={false}
        scrollEnabled={false}
        bounces={false}
        originWhitelist={["about:*", "data:*"]}
        onShouldStartLoadWithRequest={(req) =>
          req.url === "about:blank" || req.url.startsWith("data:")
        }
        onLoadEnd={() => {
          setLoaded(true);
          setTimeout(sendFeed, 120);
        }}
      />
    </View>
  );
}

function AppContent() {
  const { phantom, isLoggedIn, addresses, showLoginOptions, logout } =
    usePhantom();
  const phantomSdkReady = !!process.env.EXPO_PUBLIC_PHANTOM_SDK_KEY;
  const [tradeTokenMint, setTradeTokenMint] = useState("");
  const [tradeAmountUsd, setTradeAmountUsd] = useState("2");
  const [tradeTokenAmount, setTradeTokenAmount] = useState("");
  const [tradeOrderBusy, setTradeOrderBusy] = useState(false);
  const [tradeOrderStatus, setTradeOrderStatus] = useState(
    "CONNECT A SOLANA WALLET TO PREPARE A VERIFIED ORDER.",
  );
  const [feeChains, setFeeChains] = useState({});
  const [feeSummary, setFeeSummary] = useState(null);
  const [feeHistory, setFeeHistory] = useState([]);
  const [feeStatusText, setFeeStatusText] = useState(
    "PLATFORM FEE STATUS NOT CHECKED",
  );
  const [tradeFeePreview, setTradeFeePreview] = useState(null);
  const [tradeFeeNotice, setTradeFeeNotice] = useState("");
  const [evmStatus, setEvmStatus] = useState({});
  const [evmChain, setEvmChain] = useState("ethereum");
  const [evmTokenAddress, setEvmTokenAddress] = useState("");
  const [evmAmountUsd, setEvmAmountUsd] = useState("50");
  const [evmTokenAmount, setEvmTokenAmount] = useState("");
  const [evmTradeBusy, setEvmTradeBusy] = useState(false);
  const [evmTradeStatus, setEvmTradeStatus] = useState(
    "CONNECT YOUR BUYER WALLET IN THE SECURE EVM TRADE PAGE TO BUY OR SELL ON ETHEREUM OR BNB CHAIN.",
  );
  const [evmFeeNotice, setEvmFeeNotice] = useState("");
  const [evmLastLink, setEvmLastLink] = useState("");
  useEffect(() => {
    const address =
      addresses?.find?.((x) => x?.solana)?.solana ||
      addresses?.[0]?.solana ||
      "";
    setWalletAddress(address);
  }, [addresses]);
  const [activeTab, setActiveTab] = useState("market");
  const [radarSearchMode, setRadarSearchMode] = useState("tokens");
  const [walletView, setWalletView] = useState("track");
  const [globalQuery, setGlobalQuery] = useState("");
  const [globalResults, setGlobalResults] = useState([]);
  const [globalStatus, setGlobalStatus] = useState("");
  const [globalBusy, setGlobalBusy] = useState(false);
  const [xQuery, setXQuery] = useState("$SOL meme coin");
  const [xPosts, setXPosts] = useState([]);
  const [xStatus, setXStatus] = useState("");
  const [xBusy, setXBusy] = useState(false);
  const [spiderQuery, setSpiderQuery] = useState("");
  const [crawlerTokens, setCrawlerTokens] = useState([]);
  const [crawlerStatus, setCrawlerStatus] = useState(
    "Spider crawler connecting…",
  );
  const [crawlerBusy, setCrawlerBusy] = useState(false);
  const [marketMode, setMarketMode] = useState("gain");
  const [selectedToken, setSelectedToken] = useState(null);
  const [selectedTimeframe, setSelectedTimeframe] = useState("1h");
  const [chartCandles, setChartCandles] = useState([]);
  const [chartStatus, setChartStatus] = useState("");
  const [chartZoom, setChartZoom] = useState(8);

  const [backtestResults, setBacktestResults] = useState({});
  const [liveSignals, setLiveSignals] = useState([]);
  const [signalHistory, setSignalHistory] = useState([]),
    [signalHistoryStatus, setSignalHistoryStatus] = useState(
      "SIGN IN TO SYNC SIGNAL HISTORY",
    );
  const [tradeHistory, setTradeHistory] = useState([]),
    [tradeHistoryStatus, setTradeHistoryStatus] = useState(
      "PREMIUM ACCOUNT REQUIRED",
    );
  const [selectedTrade, setSelectedTrade] = useState(null),
    [tradeTimeframe, setTradeTimeframe] = useState("15m"),
    [tradeCandles, setTradeCandles] = useState([]),
    [tradeChartStatus, setTradeChartStatus] = useState("");
  const [signalStatus, setSignalStatus] = useState("PREMIUM ACCESS REQUIRED");
  const [signalBusy, setSignalBusy] = useState(false);
  const [signalTimeframe, setSignalTimeframe] = useState("1h");
  const [backtestBusy, setBacktestBusy] = useState({});
  const [walletAddress, setWalletAddress] = useState("");
  const [walletData, setWalletData] = useState(null);
  const [walletStatus, setWalletStatus] = useState("");
  const [walletBusy, setWalletBusy] = useState(false);
  const [portfolio, setPortfolio] = useState([]);
  const [portfolioSymbol, setPortfolioSymbol] = useState("");
  const [portfolioAmount, setPortfolioAmount] = useState("");
  const [portfolioStatus, setPortfolioStatus] = useState("");
  const [portfolioBusy, setPortfolioBusy] = useState(false);
  const [maxTradeUsd, setMaxTradeUsd] = useState(200),
    [maxOpenPositions, setMaxOpenPositions] = useState(3),
    [dailyLossLimitUsd, setDailyLossLimitUsd] = useState(10),
    [dailyProfitTargetUsd, setDailyProfitTargetUsd] = useState(20);
  const [riskDraft, setRiskDraft] = useState({
    maxTradeUsd: "200",
    maxOpenPositions: "3",
    dailyLossLimitUsd: "10",
    dailyProfitTargetUsd: "20",
  });
  const [riskSettingsSaved, setRiskSettingsSaved] = useState(false),
    [riskSettingsScope, setRiskSettingsScope] = useState("DEVICE ONLY");
  const [paid, setPaid] = useState(false),
    [trial, setTrial] = useState(false),
    [daysLeft, setDaysLeft] = useState(0);
  const [notificationsEnabled, setNotificationsEnabled] = useState(false),
    [notificationStatus, setNotificationStatus] = useState("NOTIFICATIONS OFF");
  const [trialRecommendations, setTrialRecommendations] = useState([]),
    [trialSignalStatus, setTrialSignalStatus] = useState(
      "TWO DAILY LOCAL-TIME SLOTS · 10:00 AM AND 7:00 PM",
    );
  const [authOpen, setAuthOpen] = useState(false),
    [authUrl, setAuthUrl] = useState(AUTH_URL);
  const [authToken, setAuthToken] = useState(""),
    [authUser, setAuthUser] = useState(null),
    [authStatus, setAuthStatus] = useState(
      "Sign in to start your secure 10-day research trial.",
    );
  const [billingBusy, setBillingBusy] = useState(false),
    [billingStatus, setBillingStatus] = useState(
      "SUBSCRIPTION BILLING NOT CHECKED",
    );
  const [spiderWallet, setSpiderWallet] = useState(null),
    [spiderAutomation, setSpiderAutomation] = useState(false),
    [spiderTimeframe, setSpiderTimeframe] = useState("1h"),
    [spiderRecentWithdrawals, setSpiderRecentWithdrawals] = useState([]);
  const [assistantMessages, setAssistantMessages] = useState([]),
    [assistantInput, setAssistantInput] = useState(""),
    [assistantBusy, setAssistantBusy] = useState(false),
    [assistantPersona, setAssistantPersona] = useState("command"),
    [assistantAvatarMode, setAssistantAvatarMode] = useState("orb"),
    [assistantVoiceEnabled, setAssistantVoiceEnabled] = useState(true),
    [assistantStatus, setAssistantStatus] = useState("AI ASSISTANT READY"),
    [assistantTokens, setAssistantTokens] = useState({});
  const [spiderWalletStatus, setSpiderWalletStatus] = useState(
      "SPIDER WALLET NOT CREATED",
    ),
    [spiderWalletBusy, setSpiderWalletBusy] = useState(false),
    [spiderWalletConsent, setSpiderWalletConsent] = useState(false),
    [withdrawRecipient, setWithdrawRecipient] = useState(""),
    [withdrawAmount, setWithdrawAmount] = useState(""),
    [withdrawBusy, setWithdrawBusy] = useState(false);
  async function registerRemotePush(token = authToken) {
    if (!token) {
      setNotificationStatus(
        "LOCAL ALERTS ENABLED · SIGN IN TO REGISTER REMOTE PUSH.",
      );
      return false;
    }
    const projectId =
      Constants.easConfig?.projectId ||
      Constants.expoConfig?.extra?.eas?.projectId ||
      process.env.EXPO_PUBLIC_EAS_PROJECT_ID;
    if (!projectId) {
      setNotificationStatus(
        "LOCAL ALERTS ENABLED · REMOTE PUSH NEEDS THE BUYER'S EAS PROJECT ID.",
      );
      return false;
    }
    const push = await Notifications.getExpoPushTokenAsync({ projectId });
    const expoToken = push?.data;
    if (!expoToken) throw new Error("Expo did not return a device push token.");
    await AsyncStorage.setItem("huntx_expo_push_token_v1", expoToken);
    const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
    const response = await fetch(API_BASE + "/me/push/register", {
      method: "POST",
      headers: {
        Authorization: "Bearer " + token,
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      body: JSON.stringify({
        expo_push_token: expoToken,
        platform: Platform.OS,
        timezone,
      }),
    });
    const data = await response.json();
    if (!response.ok)
      throw new Error(data.detail || "Could not register remote push.");
    setNotificationStatus(
      "LOCAL ALERTS + REMOTE PUSH REGISTERED · " + Platform.OS.toUpperCase(),
    );
    return true;
  }
  async function enableNotifications() {
    try {
      let permission = await Notifications.getPermissionsAsync();
      if (!permission.granted)
        permission = await Notifications.requestPermissionsAsync();
      if (!permission.granted) {
        setNotificationStatus("PERMISSION NOT GRANTED");
        return;
      }
      if (Platform.OS === "android")
        await Notifications.setNotificationChannelAsync("huntx-alerts", {
          name: "HUNTX Alerts",
          importance: Notifications.AndroidImportance.HIGH,
          sound: "default",
        });
      await AsyncStorage.setItem("huntx_notifications_enabled", "true");
      setNotificationsEnabled(true);
      setNotificationStatus("LOCAL ALERTS + TRIAL REMINDERS ENABLED");
      await Notifications.scheduleNotificationAsync({
        content: {
          title: "HUNTX AI alerts enabled",
          body: "You'll receive alerts for signal scans and confirmed Phantom trades.",
          sound: "default",
        },
        trigger: null,
      });
      try {
        await registerRemotePush(authToken);
      } catch (pushError) {
        setNotificationStatus(
          "LOCAL ALERTS ENABLED · REMOTE PUSH SETUP: " +
            String(pushError.message || "UNAVAILABLE"),
        );
      }
    } catch (error) {
      setNotificationStatus(
        String(error.message || "Could not enable notifications."),
      );
    }
  }
  async function scheduleTrialSignalReminders() {
    try {
      const scheduled = await Notifications.getAllScheduledNotificationsAsync();
      for (const item of scheduled) {
        if (item.content?.data?.huntxTrialSlot)
          await Notifications.cancelScheduledNotificationAsync(item.identifier);
      }
      for (const slot of [
        { hour: 10, minute: 0, key: "10:00" },
        { hour: 19, minute: 0, key: "19:00" },
      ]) {
        await Notifications.scheduleNotificationAsync({
          content: {
            title: "HUNTX · Daily trial signal",
            body: "Your local-time signal window is open. Open HUNTX to fetch today's high-priority market setup.",
            sound: "default",
            data: { huntxTrialSlot: slot.key },
          },
          trigger: { hour: slot.hour, minute: slot.minute, repeats: true },
        });
      }
    } catch (error) {
      setNotificationStatus(
        "LOCAL REMINDERS COULD NOT BE SCHEDULED · " +
          String(error.message || ""),
      );
    }
  }
  async function fetchTrialRecommendations(token = authToken) {
    if (!token || !trial) return;
    try {
      const zone = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
      const response = await fetch(
        API_BASE +
          "/me/trial/recommendations?timezone=" +
          encodeURIComponent(zone),
        {
          headers: {
            Authorization: "Bearer " + token,
            Accept: "application/json",
          },
          cache: "no-store",
        },
      );
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.detail || "Trial signal check unavailable");
      const items = Array.isArray(data.recommendations)
        ? data.recommendations
        : [];
      setTrialRecommendations(items);
      const seenRaw = await AsyncStorage.getItem(
        "huntx_trial_signal_alerts_v1",
      );
      const seen = new Set(seenRaw ? JSON.parse(seenRaw) : []);
      const fresh = items.filter(
        (item) => item.signal && !seen.has(data.local_date + ":" + item.slot),
      );
      for (const item of fresh) {
        const signal = item.signal;
        await sendLocalAlert(
          "HUNTX · " + item.slot + " trial signal",
          String(signal.symbol || "Token") +
            " · " +
            String(signal.setup || "LONG_SETUP").replace("_", " ") +
            " · " +
            String(signal.timeframe || "1h"),
        );
        seen.add(data.local_date + ":" + item.slot);
      }
      await AsyncStorage.setItem(
        "huntx_trial_signal_alerts_v1",
        JSON.stringify(Array.from(seen).slice(-40)),
      );
      setTrialSignalStatus(
        items.length
          ? "TODAY'S TRIAL SIGNALS · " + items.length + " OF 2 SLOTS AVAILABLE"
          : "WAITING FOR A QUALIFIED LIVE SETUP · NO SIGNALS ARE FABRICATED",
      );
    } catch (error) {
      setTrialSignalStatus(
        String(error.message || "Trial recommendations unavailable"),
      );
    }
  }
  async function sendLocalAlert(title, body) {
    if (!notificationsEnabled) return;
    try {
      await Notifications.scheduleNotificationAsync({
        content: { title, body, sound: "default" },
        trigger: null,
      });
    } catch (error) {}
  }
  useEffect(() => {
    AsyncStorage.getItem("huntx_notifications_enabled")
      .then(async (value) => {
        if (value === "true") {
          const p = await Notifications.getPermissionsAsync();
          if (p.granted) {
            setNotificationsEnabled(true);
            setNotificationStatus("LOCAL ALERTS + TRIAL REMINDERS ENABLED");
          }
        }
      })
      .catch(() => {});
  }, []);
  useEffect(() => {
    if (!authToken || !trial) return;
    fetchTrialRecommendations(authToken);
    const subscription = AppState.addEventListener("change", (state) => {
      if (state === "active") {
        fetchTrialRecommendations(authToken);
        if (notificationsEnabled) scheduleTrialSignalReminders();
      }
    });
    const timer = setInterval(() => {
      if (AppState.currentState === "active")
        fetchTrialRecommendations(authToken);
    }, 60000);
    if (notificationsEnabled) scheduleTrialSignalReminders();
    return () => {
      subscription.remove();
      clearInterval(timer);
    };
  }, [authToken, trial, notificationsEnabled]);
  useEffect(() => {
    if (activeTab !== "signals" || !paid || !authToken) return;
    loadSignalHistory(authToken);
    refreshLiveSignals();
    const timer = setInterval(() => {
      if (AppState.currentState === "active") refreshLiveSignals();
    }, 300000);
    return () => clearInterval(timer);
  }, [activeTab, paid, authToken, signalTimeframe]);
  useEffect(() => {
    if (activeTab !== "auto" || !paid || !authToken) return;
    loadTradeHistory(authToken);
    const timer = setInterval(() => {
      if (AppState.currentState === "active") loadTradeHistory(authToken);
    }, 30000);
    return () => clearInterval(timer);
  }, [activeTab, paid, authToken]);
  async function loadEntitlements(token) {
    const response = await fetch(API_BASE + "/me/entitlements", {
      headers: { Authorization: "Bearer " + token, Accept: "application/json" },
      cache: "no-store",
    });
    const data = await response.json();
    if (!response.ok)
      throw new Error(data.detail || "Could not verify account access.");
    setPaid(!!data.paid);
    setTrial(!!data.trial_active);
    setDaysLeft(Math.ceil(Number(data.trial_days || 0)));
    setAuthUser({ id: data.id, email: data.email });
    setAuthStatus(
      data.paid
        ? "PREMIUM SUBSCRIPTION ACTIVE"
        : data.trial_active
          ? "RESEARCH TRIAL ACTIVE"
          : "TRIAL ENDED · PREMIUM REQUIRED",
    );
    return data;
  }
  async function startSubscriptionCheckout() {
    if (!authToken) {
      setBillingStatus("SIGN IN BEFORE STARTING A SUBSCRIPTION.");
      return;
    }
    if (billingBusy) return;
    setBillingBusy(true);
    setBillingStatus("CREATING SECURE HOSTED CHECKOUT…");
    try {
      const response = await fetch(API_BASE + "/me/billing/checkout", {
        method: "POST",
        headers: {
          Authorization: "Bearer " + authToken,
          Accept: "application/json",
        },
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : data.detail?.message ||
              "Subscription checkout is not configured.",
        );
      if (!data.checkout_url)
        throw new Error("Payment provider did not return a checkout link.");
      await Linking.openURL(data.checkout_url);
      setBillingStatus(
        "SECURE CHECKOUT OPENED · ACCESS ACTIVATES AFTER VERIFIED PAYMENT CONFIRMATION.",
      );
    } catch (error) {
      setBillingStatus(
        String(error.message || "Could not start subscription checkout."),
      );
    } finally {
      setBillingBusy(false);
    }
  }
  async function refreshBillingStatus() {
    if (!authToken) {
      setBillingStatus("SIGN IN TO CHECK SUBSCRIPTION STATUS.");
      return;
    }
    setBillingBusy(true);
    try {
      const response = await fetch(API_BASE + "/me/billing/status", {
        headers: {
          Authorization: "Bearer " + authToken,
          Accept: "application/json",
        },
        cache: "no-store",
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.detail || "Subscription status unavailable.");
      await loadEntitlements(authToken);
      const active = (data.subscriptions || []).find((x) =>
        ["active", "trialing"].includes(x.status),
      );
      setBillingStatus(
        active
          ? "SUBSCRIPTION " +
              String(active.status).toUpperCase() +
              " · ACCESS VERIFIED BY SERVER"
          : "NO ACTIVE PAID SUBSCRIPTION · " +
              (data.subscriptions || []).length +
              " RECORD(S)",
      );
    } catch (error) {
      setBillingStatus(
        String(error.message || "Subscription status unavailable."),
      );
    } finally {
      setBillingBusy(false);
    }
  }
  async function openBillingPortal() {
    if (!authToken) {
      setBillingStatus("SIGN IN TO MANAGE YOUR SUBSCRIPTION.");
      return;
    }
    setBillingBusy(true);
    setBillingStatus("OPENING SECURE SUBSCRIPTION MANAGEMENT…");
    try {
      const response = await fetch(API_BASE + "/me/billing/portal", {
        method: "POST",
        headers: {
          Authorization: "Bearer " + authToken,
          Accept: "application/json",
        },
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Billing management is not configured.",
        );
      if (!data.portal_url)
        throw new Error("Payment provider did not return a management link.");
      await Linking.openURL(data.portal_url);
      setBillingStatus(
        "SUBSCRIPTION MANAGEMENT OPENED · CHANGES SYNC AFTER VERIFIED PROVIDER EVENTS.",
      );
    } catch (error) {
      setBillingStatus(
        String(error.message || "Could not open subscription management."),
      );
    } finally {
      setBillingBusy(false);
    }
  }
  async function loadSpiderWallet() {
    if (!authToken) return;
    try {
      const response = await fetch(API_BASE + "/me/spider-wallet", {
        headers: {
          Authorization: "Bearer " + authToken,
          Accept: "application/json",
        },
        cache: "no-store",
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.detail || "Spider Wallet status unavailable.");
      setSpiderWallet(data.wallet || null);
      setSpiderRecentWithdrawals(data.recent_withdrawals || []);
      setSpiderAutomation(!!data.automation?.enabled);
      setSpiderTimeframe(data.automation?.timeframe || "1h");
      setSpiderWalletStatus(
        data.wallet
          ? data.automation?.enabled
            ? "AUTONOMOUS MODE REQUESTED · WORKER HEARTBEAT " +
              (data.worker_healthy ? "HEALTHY" : "NOT HEALTHY") +
              " · LAST SCAN " +
              (data.automation?.last_scan_at || "NOT RECORDED") +
              (data.automation?.last_error
                ? " · " + data.automation.last_error
                : "")
            : "WALLET READY · AUTOMATION PAUSED"
          : data.provider_configured
            ? "READY TO CREATE YOUR SEPARATE SPIDER WALLET"
            : "PROVIDER OR SOLANA POLICY SETUP REQUIRED",
      );
    } catch (error) {
      setSpiderWalletStatus(
        String(error.message || "Spider Wallet status unavailable."),
      );
    }
  }
  async function createSpiderWallet() {
    if (TEST_MODE) {
      setSpiderWalletStatus(
        "TEST APK · LIVE WALLET CREATION IS DISABLED. Use a buyer-configured production build for real-money wallet actions.",
      );
      return;
    }
    if (!authToken || !paid || !spiderWalletConsent) {
      setSpiderWalletStatus(
        "PREMIUM SIGN-IN AND EXPLICIT MANAGED-WALLET CONSENT ARE REQUIRED.",
      );
      return;
    }
    setSpiderWalletBusy(true);
    setSpiderWalletStatus("CREATING YOUR SEPARATE SPIDER WALLET…");
    try {
      const response = await fetch(API_BASE + "/me/spider-wallet/create", {
        method: "POST",
        headers: {
          Authorization: "Bearer " + authToken,
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        body: JSON.stringify({ accept_managed_wallet_terms: true }),
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.detail || "Spider Wallet creation failed.");
      setSpiderWallet(data.wallet || null);
      setSpiderWalletConsent(false);
      setSpiderWalletStatus(
        "SPIDER WALLET CREATED · " +
          String(data.wallet?.address || "ADDRESS UNAVAILABLE"),
      );
      await loadSpiderWallet();
    } catch (error) {
      setSpiderWalletStatus(
        String(error.message || "Spider Wallet creation failed."),
      );
    } finally {
      setSpiderWalletBusy(false);
    }
  }
  async function submitSpiderWithdrawal() {
    if (TEST_MODE) {
      setSpiderWalletStatus("TEST APK · LIVE WITHDRAWALS ARE DISABLED.");
      return;
    }
    if (
      !authToken ||
      !spiderWallet ||
      !withdrawRecipient.trim() ||
      !withdrawAmount.trim()
    ) {
      setSpiderWalletStatus(
        "ENTER A DESTINATION ADDRESS AND WITHDRAWAL AMOUNT.",
      );
      return;
    }
    Alert.alert(
      "Confirm Spider Wallet withdrawal",
      "Send " +
        withdrawAmount +
        " SOL from your separate Spider Wallet to:\n" +
        withdrawRecipient +
        "\n\nOnly continue if you control this destination address.",
      [
        { text: "CANCEL", style: "cancel" },
        {
          text: "CONFIRM WITHDRAWAL",
          style: "destructive",
          onPress: async () => {
            setWithdrawBusy(true);
            setSpiderWalletStatus("BUILDING AND SUBMITTING WITHDRAWAL…");
            try {
              const response = await fetch(
                API_BASE + "/me/spider-wallet/withdraw",
                {
                  method: "POST",
                  headers: {
                    Authorization: "Bearer " + authToken,
                    "Content-Type": "application/json",
                    Accept: "application/json",
                  },
                  body: JSON.stringify({
                    recipient: withdrawRecipient.trim(),
                    amount_sol: withdrawAmount,
                    confirm: true,
                  }),
                },
              );
              const data = await response.json();
              if (!response.ok)
                throw new Error(data.detail || "Withdrawal failed.");
              setSpiderWalletStatus(
                "WITHDRAWAL " +
                  String(data.status || "SUBMITTED") +
                  " · " +
                  String(data.signature || ""),
              );
              setWithdrawAmount("");
              await loadSpiderWallet();
            } catch (error) {
              setSpiderWalletStatus(
                String(error.message || "Withdrawal failed."),
              );
            } finally {
              setWithdrawBusy(false);
            }
          },
        },
      ],
    );
  }
  async function configureSpiderAutomation(enabled) {
    if (TEST_MODE && enabled) {
      setSpiderWalletStatus(
        "TEST APK · LIVE AUTOMATIC TRADING IS DISABLED. Use a buyer-configured production build after provider and signing-policy verification.",
      );
      return;
    }
    if (!authToken || !spiderWallet || (enabled && !paid)) {
      setSpiderWalletStatus(
        "CREATE YOUR SPIDER WALLET; PREMIUM IS REQUIRED ONLY TO ENABLE AUTOMATION.",
      );
      return;
    }
    setSpiderWalletBusy(true);
    setSpiderWalletStatus(
      enabled
        ? "REQUESTING AUTONOMOUS TRADING ENABLE…"
        : "PAUSING SPIDER WALLET…",
    );
    try {
      const endpoint = enabled
        ? "/me/spider-wallet/automation"
        : "/me/spider-wallet/pause";
      const response = await fetch(API_BASE + endpoint, {
        method: enabled ? "PUT" : "POST",
        headers: {
          Authorization: "Bearer " + authToken,
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        body: enabled
          ? JSON.stringify({
              enabled: true,
              timeframe: spiderTimeframe,
              confirm_risk: true,
            })
          : JSON.stringify({}),
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(
          data.detail || "Could not update Spider Wallet automation.",
        );
      setSpiderAutomation(!!data.enabled);
      setSpiderWalletStatus(
        data.enabled
          ? "AUTONOMOUS TRADING ENABLED · CHECK WORKER MONITORING"
          : "SPIDER WALLET AUTOMATION PAUSED",
      );
      await loadSpiderWallet();
    } catch (error) {
      setSpiderWalletStatus(
        String(error.message || "Could not update Spider Wallet automation."),
      );
    } finally {
      setSpiderWalletBusy(false);
    }
  }
  async function loadAssistantTokens(mints) {
    if (!Array.isArray(mints) || !mints.length) return;
    const results = await Promise.all(
      mints.map(async (mint) => {
        try {
          const r = await fetch(
            API_BASE +
              "/crawler/search?q=" +
              encodeURIComponent(mint) +
              "&chain=all&limit=8",
            { headers: { Accept: "application/json" }, cache: "no-store" },
          );
          const d = await r.json();
          if (!r.ok) throw new Error(d.detail || "Token lookup failed");
          const rows = Array.isArray(d.tokens) ? d.tokens : [];
          const match =
            rows.find(
              (t) =>
                String(t.tokenAddress || "").toLowerCase() ===
                mint.toLowerCase(),
            ) ||
            rows[0] ||
            null;
          return [
            mint,
            match
              ? { status: "FOUND", token: match }
              : { status: "NOT_INDEXED", token: null },
          ];
        } catch (error) {
          return [
            mint,
            {
              status: "UNAVAILABLE",
              token: null,
              error: String(error.message || "lookup failed"),
            },
          ];
        }
      }),
    );
    setAssistantTokens((prev) => ({ ...prev, ...Object.fromEntries(results) }));
  }
  async function sendAssistantMessage() {
    const message = assistantInput.trim();
    if (!message || assistantBusy) return;
    if (!authToken || !paid) {
      setAssistantStatus(
        "SIGN IN AND ACTIVATE PREMIUM TO USE THE HUNTX AI ASSISTANT.",
      );
      return;
    }
    const next = [
      ...assistantMessages,
      { role: "user", content: message },
    ].slice(-12);
    setAssistantMessages(next);
    setAssistantInput("");
    setAssistantBusy(true);
    setAssistantStatus("THINKING…");
    try {
      const response = await fetch(API_BASE + "/me/assistant/chat", {
        method: "POST",
        headers: {
          Authorization: "Bearer " + authToken,
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        body: JSON.stringify({ persona: assistantPersona, messages: next }),
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.detail || "Assistant request failed.");
      const completed = [
        ...next,
        { role: "assistant", content: String(data.reply || "") },
      ].slice(-12);
      setAssistantMessages(completed);
      await AsyncStorage.setItem(
        "huntx_assistant_history_v1",
        JSON.stringify(completed),
      );
      const mints = Array.isArray(data.token_mints)
        ? data.token_mints
        : extractSolanaMints(data.reply);
      loadAssistantTokens(mints);
      setAssistantStatus(
        "ONLINE · " +
          String(data.model || "HUNTX AI").toUpperCase() +
          " · " +
          data.remaining_daily_messages +
          " MESSAGES LEFT TODAY",
      );
      if (assistantVoiceEnabled && data.reply)
        Speech.speak(String(data.reply).slice(0, 3500), {
          language: "en-US",
          rate: assistantPersona === "sentinel" ? 0.9 : 0.96,
          pitch: assistantPersona === "sentinel" ? 0.88 : 1.02,
        });
    } catch (error) {
      const failed = [
        ...next,
        {
          role: "assistant",
          content:
            "I couldn't reach the HUNTX assistant service: " +
            String(error.message || "provider unavailable"),
        },
      ].slice(-12);
      setAssistantMessages(failed);
      setAssistantStatus(String(error.message || "ASSISTANT OFFLINE"));
    } finally {
      setAssistantBusy(false);
    }
  }
  async function clearAssistantHistory() {
    await Speech.stop();
    setAssistantMessages([]);
    setAssistantTokens({});
    await AsyncStorage.removeItem("huntx_assistant_history_v1");
    setAssistantStatus("CONVERSATION CLEARED");
  }
  async function handleAuthMessage(event) {
    try {
      const message = JSON.parse(event.nativeEvent.data || "{}");
      if (message.type === "authenticated" && message.token) {
        await SecureStore.setItemAsync("huntx_auth_token", message.token);
        setAuthToken(message.token);
        setAuthUser(message.user || null);
        await loadEntitlements(message.token);
        setAuthOpen(false);
      } else if (message.type === "signed_out") {
        try {
          const pushToken = await AsyncStorage.getItem(
            "huntx_expo_push_token_v1",
          );
          if (pushToken && authToken)
            await fetch(API_BASE + "/me/push/register", {
              method: "DELETE",
              headers: {
                Authorization: "Bearer " + authToken,
                "Content-Type": "application/json",
                Accept: "application/json",
              },
              body: JSON.stringify({ expo_push_token: pushToken }),
            });
          await AsyncStorage.removeItem("huntx_expo_push_token_v1");
        } catch (pushError) {}
        await SecureStore.deleteItemAsync("huntx_auth_token");
        setAuthToken("");
        setAuthUser(null);
        setPaid(false);
        setTrial(false);
        setDaysLeft(0);
        setAuthStatus("Signed out. Sign in to access your HUNTX account.");
        setAuthOpen(false);
      }
    } catch (error) {
      setAuthStatus(
        String(error.message || "Could not process account session."),
      );
    }
  }
  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const token = await SecureStore.getItemAsync("huntx_auth_token");
        if (!token) return;
        if (alive) {
          setAuthToken(token);
          await loadEntitlements(token);
        }
      } catch (error) {
        if (alive) {
          await SecureStore.deleteItemAsync("huntx_auth_token");
          setAuthToken("");
          setAuthUser(null);
          setPaid(false);
          setTrial(false);
          setDaysLeft(0);
          setAuthStatus("Your session expired. Sign in again.");
        }
      }
    })();
    return () => {
      alive = false;
    };
  }, []);
  useEffect(() => {
    if ((activeTab === "auto" || activeTab === "wallet") && authToken)
      loadSpiderWallet();
  }, [activeTab, authToken]);
  useEffect(() => {
    loadFeeStatus();
    loadEvmStatus();
  }, []);
  useEffect(() => {
    if (authToken) loadMyFees(authToken);
  }, [authToken]);
  useEffect(() => {
    AsyncStorage.getItem("huntx_assistant_history_v1")
      .then((raw) => {
        if (raw) {
          const parsed = JSON.parse(raw);
          if (Array.isArray(parsed)) setAssistantMessages(parsed.slice(-12));
        }
      })
      .catch(() => {});
  }, []);
  useEffect(() => {
    AsyncStorage.getItem("huntx_portfolio_v1")
      .then((raw) => {
        if (raw) {
          const parsed = JSON.parse(raw);
          if (Array.isArray(parsed)) setPortfolio(parsed);
        }
      })
      .catch(() => {});
  }, []);
  useEffect(() => {
    AsyncStorage.getItem("huntx_risk_settings_v1")
      .then((raw) => {
        if (!raw) return;
        const v = JSON.parse(raw);
        if (Number.isFinite(v.maxTradeUsd) && v.maxTradeUsd > 0)
          setMaxTradeUsd(v.maxTradeUsd);
        if (Number.isInteger(v.maxOpenPositions) && v.maxOpenPositions >= 1)
          setMaxOpenPositions(v.maxOpenPositions);
        if (Number.isFinite(v.dailyLossLimitUsd) && v.dailyLossLimitUsd > 0)
          setDailyLossLimitUsd(v.dailyLossLimitUsd);
        if (
          Number.isFinite(v.dailyProfitTargetUsd) &&
          v.dailyProfitTargetUsd > 0
        )
          setDailyProfitTargetUsd(v.dailyProfitTargetUsd);
      })
      .catch(() => {});
  }, []);
  useEffect(() => {
    setRiskDraft({
      maxTradeUsd: String(maxTradeUsd),
      maxOpenPositions: String(maxOpenPositions),
      dailyLossLimitUsd: String(dailyLossLimitUsd),
      dailyProfitTargetUsd: String(dailyProfitTargetUsd),
    });
  }, [maxTradeUsd, maxOpenPositions, dailyLossLimitUsd, dailyProfitTargetUsd]);
  async function saveRiskDraft() {
    const next = {
      maxTradeUsd: Number(riskDraft.maxTradeUsd),
      maxOpenPositions: Number(riskDraft.maxOpenPositions),
      dailyLossLimitUsd: Number(riskDraft.dailyLossLimitUsd),
      dailyProfitTargetUsd: Number(riskDraft.dailyProfitTargetUsd),
    };
    if (
      !Number.isFinite(next.maxTradeUsd) ||
      next.maxTradeUsd <= 0 ||
      !Number.isSafeInteger(next.maxOpenPositions) ||
      next.maxOpenPositions < 1 ||
      !Number.isFinite(next.dailyLossLimitUsd) ||
      next.dailyLossLimitUsd <= 0 ||
      !Number.isFinite(next.dailyProfitTargetUsd) ||
      next.dailyProfitTargetUsd <= 0
    ) {
      setRiskSettingsSaved(false);
      setRiskSettingsScope(
        "ENTER A POSITIVE MAXIMUM PER TRADE, DAILY LIMITS, AND A WHOLE NUMBER OF OPEN POSITIONS",
      );
      return;
    }
    setMaxTradeUsd(next.maxTradeUsd);
    setMaxOpenPositions(next.maxOpenPositions);
    setDailyLossLimitUsd(next.dailyLossLimitUsd);
    setDailyProfitTargetUsd(next.dailyProfitTargetUsd);
    await saveRiskSettings(next);
  }
  async function saveRiskSettings(next) {
    if (
      !Number.isFinite(Number(next.maxTradeUsd)) ||
      Number(next.maxTradeUsd) <= 0
    ) {
      setRiskSettingsSaved(false);
      setRiskSettingsScope("ENTER A POSITIVE MAXIMUM PER TRADE");
      return;
    }
    try {
      await AsyncStorage.setItem(
        "huntx_risk_settings_v1",
        JSON.stringify(next),
      );
      if (authToken && paid) {
        const response = await fetch(API_BASE + "/me/risk-settings", {
          method: "PUT",
          headers: {
            Authorization: "Bearer " + authToken,
            "Content-Type": "application/json",
            Accept: "application/json",
          },
          body: JSON.stringify({
            max_trade_usd: next.maxTradeUsd,
            max_open_positions: next.maxOpenPositions,
            daily_loss_limit_usd: next.dailyLossLimitUsd,
            daily_profit_target_usd: next.dailyProfitTargetUsd,
          }),
        });
        const data = await response.json();
        if (!response.ok)
          throw new Error(data.detail || "Could not sync risk settings");
        setRiskSettingsSaved(true);
        setRiskSettingsScope("ACCOUNT SYNC");
      } else {
        setRiskSettingsSaved(true);
        setRiskSettingsScope(
          "DEVICE ONLY · PREMIUM SIGN-IN REQUIRED FOR SERVER SYNC",
        );
      }
    } catch (e) {
      setRiskSettingsSaved(false);
      setRiskSettingsScope(String(e.message || "RISK SETTINGS SYNC FAILED"));
    }
  }
  function updateRiskSetting(key, value) {
    const next = {
      maxTradeUsd,
      maxOpenPositions,
      dailyLossLimitUsd,
      dailyProfitTargetUsd,
      [key]: value,
    };
    if (key === "maxTradeUsd") setMaxTradeUsd(value);
    if (key === "maxOpenPositions") setMaxOpenPositions(value);
    if (key === "dailyLossLimitUsd") setDailyLossLimitUsd(value);
    if (key === "dailyProfitTargetUsd") setDailyProfitTargetUsd(value);
    saveRiskSettings(next);
  }
  async function loadAccountRiskSettings(token) {
    try {
      const response = await fetch(API_BASE + "/me/risk-settings", {
        headers: {
          Authorization: "Bearer " + token,
          Accept: "application/json",
        },
        cache: "no-store",
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.detail || "Risk settings are not synced");
      let v = data.settings;
      if (!data.configured) {
        const raw = await AsyncStorage.getItem("huntx_risk_settings_v1");
        if (raw) {
          const local = JSON.parse(raw);
          v = {
            max_trade_usd: Number(local.maxTradeUsd),
            max_open_positions: Number(local.maxOpenPositions),
            daily_loss_limit_usd: Number(local.dailyLossLimitUsd),
            daily_profit_target_usd: Number(local.dailyProfitTargetUsd),
          };
        }
        const save = await fetch(API_BASE + "/me/risk-settings", {
          method: "PUT",
          headers: {
            Authorization: "Bearer " + token,
            "Content-Type": "application/json",
            Accept: "application/json",
          },
          body: JSON.stringify(v),
        });
        const saved = await save.json();
        if (!save.ok)
          throw new Error(
            saved.detail || "Could not migrate risk settings to your account",
          );
        v = saved.settings;
      }
      if (v) {
        setMaxTradeUsd(Number(v.max_trade_usd));
        setMaxOpenPositions(Number(v.max_open_positions));
        setDailyLossLimitUsd(Number(v.daily_loss_limit_usd));
        setDailyProfitTargetUsd(Number(v.daily_profit_target_usd));
        await AsyncStorage.setItem(
          "huntx_risk_settings_v1",
          JSON.stringify({
            maxTradeUsd: Number(v.max_trade_usd),
            maxOpenPositions: Number(v.max_open_positions),
            dailyLossLimitUsd: Number(v.daily_loss_limit_usd),
            dailyProfitTargetUsd: Number(v.daily_profit_target_usd),
          }),
        );
        setRiskSettingsSaved(true);
        setRiskSettingsScope("ACCOUNT SYNC");
      }
    } catch (e) {
      setRiskSettingsScope(
        String(e.message || "ACCOUNT RISK SETTINGS NOT SYNCED"),
      );
    }
  }
  async function savePortfolio(next) {
    setPortfolio(next);
    try {
      await AsyncStorage.setItem("huntx_portfolio_v1", JSON.stringify(next));
      setPortfolioStatus("PORTFOLIO SAVED ON THIS DEVICE");
    } catch (e) {
      setPortfolioStatus("Could not save portfolio on this device.");
    }
  }
  async function addPortfolioAsset() {
    if (!allowed) {
      setPortfolioStatus(
        "Your 10-day trial has ended. Subscribe to restore portfolio access.",
      );
      return;
    }
    const query = portfolioSymbol.trim(),
      amount = Number(portfolioAmount);
    if (!query || !Number.isFinite(amount) || amount <= 0) {
      setPortfolioStatus(
        "Enter a token name or contract and a positive holding amount.",
      );
      return;
    }
    setPortfolioBusy(true);
    setPortfolioStatus("Finding the token's live market pair…");
    try {
      const response = await fetch(
        API_BASE +
          "/crawler/search?q=" +
          encodeURIComponent(query) +
          "&chain=all&limit=20",
      );
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.detail || "Token lookup unavailable");
      const token = (data.tokens || []).find(
        (t) => t.priceUsd && t.tokenAddress,
      );
      if (!token)
        throw new Error(
          "No priced market pair found. Try its contract address.",
        );
      const key =
        String(token.chainId) + ":" + String(token.tokenAddress).toLowerCase();
      const existing = portfolio.find((x) => x.key === key);
      const next = existing
        ? portfolio.map((x) =>
            x.key === key
              ? {
                  ...x,
                  amount: Number(x.amount) + amount,
                  priceUsd: Number(token.priceUsd),
                  logo: token.logo || x.logo,
                }
              : x,
          )
        : [
            ...portfolio,
            {
              key,
              chainId: token.chainId,
              tokenAddress: token.tokenAddress,
              symbol: token.symbol || token.name,
              name: token.name || token.symbol,
              logo: token.logo || null,
              amount,
              priceUsd: Number(token.priceUsd),
              addedAt: Date.now(),
            },
          ];
      await savePortfolio(next);
      setPortfolioSymbol("");
      setPortfolioAmount("");
    } catch (error) {
      setPortfolioStatus(String(error.message || "Could not add holding."));
    } finally {
      setPortfolioBusy(false);
    }
  }
  async function refreshPortfolio() {
    if (!allowed) {
      setPortfolioStatus(
        "Your 10-day trial has ended. Subscribe to restore portfolio access.",
      );
      return;
    }
    if (!portfolio.length) return;
    setPortfolioBusy(true);
    setPortfolioStatus("Refreshing market prices…");
    try {
      const next = await Promise.all(
        portfolio.map(async (item) => {
          try {
            const r = await fetch(
              API_BASE +
                "/crawler/search?q=" +
                encodeURIComponent(item.tokenAddress) +
                "&chain=all&limit=20",
            );
            const d = await r.json();
            const match = (d.tokens || []).find(
              (t) =>
                String(t.tokenAddress).toLowerCase() ===
                  String(item.tokenAddress).toLowerCase() && t.priceUsd,
            );
            return match
              ? {
                  ...item,
                  priceUsd: Number(match.priceUsd),
                  logo: match.logo || item.logo,
                  change24h: match.change24h,
                }
              : item;
          } catch (e) {
            return item;
          }
        }),
      );
      await savePortfolio(next);
      setPortfolioStatus(
        "Prices refreshed where live market data was available.",
      );
    } finally {
      setPortfolioBusy(false);
    }
  }
  useEffect(() => {
    if (authToken && paid) {
      loadSignalHistory(authToken);
      loadTradeHistory(authToken);
      loadAccountRiskSettings(authToken);
      loadEvmStatus();
    }
  }, [authToken, paid]);
  useEffect(() => {
    if (!authToken || !paid) return;
    const timer = setInterval(() => {
      loadTradeHistory(authToken);
    }, 30000);
    return () => clearInterval(timer);
  }, [authToken, paid]);
  useEffect(() => {
    if (!selectedTrade) {
      setTradeCandles([]);
      setTradeChartStatus("");
      return;
    }
    let active = true;
    setTradeCandles([]);
    setTradeChartStatus("Loading real trade candles…");
    const pool = selectedTrade.pool_address || selectedTrade.poolAddress;
    const chain = selectedTrade.chain_id || selectedTrade.chainId;
    if (!pool || !chain) {
      setTradeChartStatus("No indexed pool is linked to this trade.");
      return () => {
        active = false;
      };
    }
    const controller = new AbortController();
    fetch(
      API_BASE +
        "/crawler/chart/" +
        encodeURIComponent(chain) +
        "/" +
        encodeURIComponent(pool) +
        "?timeframe=" +
        encodeURIComponent(tradeTimeframe) +
        "&limit=120",
      {
        headers: { Accept: "application/json" },
        cache: "no-store",
        signal: controller.signal,
      },
    )
      .then(async (r) => {
        const d = await r.json();
        if (!r.ok) throw new Error(d.detail || "Chart unavailable");
        return d;
      })
      .then((d) => {
        if (active) {
          const rows = (d.candles || []).filter((c) =>
            [c.open, c.high, c.low, c.close].every((v) =>
              Number.isFinite(Number(v)),
            ),
          );
          setTradeCandles(rows);
          setTradeChartStatus(
            rows.length
              ? "REAL " + tradeTimeframe.toUpperCase() + " CANDLES"
              : "No historical candles available.",
          );
        }
      })
      .catch((e) => {
        if (active)
          setTradeChartStatus(String(e.message || "Trade chart unavailable"));
      });
    return () => {
      active = false;
      controller.abort();
    };
  }, [selectedTrade, tradeTimeframe]);
  const portfolioValue = portfolio.reduce(
    (sum, item) =>
      sum + (Number(item.amount) || 0) * (Number(item.priceUsd) || 0),
    0,
  );
  const allowed = paid || trial;
  const marketFilteredTokens = crawlerTokens.filter((t) =>
    marketMode === "gain"
      ? t.change24h != null &&
        Number.isFinite(Number(t.change24h)) &&
        Number(t.change24h) > 0
      : marketMode === "loss"
        ? t.change24h != null &&
          Number.isFinite(Number(t.change24h)) &&
          Number(t.change24h) < 0
        : t.isNew === true ||
          (t.ageMinutes != null &&
            Number.isFinite(Number(t.ageMinutes)) &&
            Number(t.ageMinutes) <= 1440),
  );
  const marketRows = marketFilteredTokens.slice(0, 30);

  async function analyzeWallet() {
    if (!allowed) {
      setWalletStatus(
        "Your 10-day trial has ended. Subscribe to restore wallet analysis.",
      );
      return;
    }
    const address = walletAddress.trim();
    if (!address) {
      setWalletStatus("Enter a public Solana wallet address.");
      return;
    }
    setWalletBusy(true);
    setWalletStatus("Reading public on-chain data…");
    try {
      const response = await fetch(
        API_BASE + "/wallet/solana/" + encodeURIComponent(address),
      );
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Wallet lookup failed");
      setWalletData(data);
      setWalletStatus("WALLET SNAPSHOT READY");
    } catch (error) {
      setWalletData(null);
      setWalletStatus(String(error.message || "Wallet analysis unavailable"));
    } finally {
      setWalletBusy(false);
    }
  }
  async function runTokenBacktest(token) {
    if (!allowed) {
      setBacktestResults((old) => ({
        ...old,
        [String(token.chainId) + ":" + String(token.pairAddress || "")]:
          "Your 10-day trial has ended. Subscribe to restore research tools.",
      }));
      return;
    }
    const key = String(token.chainId) + ":" + String(token.pairAddress || "");
    if (!token.pairAddress) {
      setBacktestResults((old) => ({
        ...old,
        [key]: "No indexed pool address is available for this token.",
      }));
      return;
    }
    setBacktestBusy((old) => ({ ...old, [key]: true }));
    setBacktestResults((old) => ({
      ...old,
      [key]: "Loading historical hourly candles…",
    }));
    try {
      const response = await fetch(
        API_BASE +
          "/crawler/backtest/" +
          encodeURIComponent(token.chainId) +
          "/" +
          encodeURIComponent(token.pairAddress),
      );
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Backtest unavailable");
      if (!data.available) {
        setBacktestResults((old) => ({
          ...old,
          [key]: data.reason || "Not enough history.",
        }));
        return;
      }
      setBacktestResults((old) => ({ ...old, [key]: data }));
    } catch (error) {
      setBacktestResults((old) => ({
        ...old,
        [key]: String(error.message || "Backtest unavailable"),
      }));
    } finally {
      setBacktestBusy((old) => ({ ...old, [key]: false }));
    }
  }

  async function loadSignalHistory(token = authToken) {
    if (!token) {
      setSignalHistoryStatus("Sign in to sync signal history.");
      return;
    }
    try {
      const r = await fetch(API_BASE + "/me/signals/history?limit=100", {
        headers: {
          Authorization: "Bearer " + token,
          Accept: "application/json",
        },
        cache: "no-store",
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || "Signal history unavailable");
      setSignalHistory(Array.isArray(d.items) ? d.items : []);
      setSignalHistoryStatus(
        "ACCOUNT SYNC · " + Number(d.count || 0) + " SAVED SIGNALS",
      );
    } catch (e) {
      setSignalHistoryStatus(String(e.message || "Signal history unavailable"));
    }
  }
  async function loadFeeStatus() {
    try {
      const response = await fetch(API_BASE + "/fees/status", {
        headers: { Accept: "application/json" },
        cache: "no-store",
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.detail || "Fee status unavailable");
      const chains = data.chains || {};
      setFeeChains(chains);
      const parts = ["solana", "ethereum", "bsc"].map((chainKey) => {
        const item = chains[chainKey];
        return (
          chainKey.toUpperCase() + " " + (item ? item.status : "NOT_CONFIGURED")
        );
      });
      setFeeStatusText("1% PLATFORM FEE · " + parts.join(" · "));
    } catch (error) {
      setFeeStatusText(
        "1% PLATFORM FEE STATUS UNAVAILABLE · " +
          String(error.message || "NOT CONFIGURED"),
      );
    }
  }
  async function loadMyFees(token = authToken) {
    if (!token) {
      setFeeSummary(null);
      setFeeHistory([]);
      return;
    }
    try {
      const response = await fetch(API_BASE + "/me/fees?limit=50", {
        headers: {
          Authorization: "Bearer " + token,
          Accept: "application/json",
        },
        cache: "no-store",
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.detail || "Fee history unavailable");
      setFeeSummary(data);
      setFeeHistory(Array.isArray(data.items) ? data.items : []);
      setFeeStatusText(
        "TOTAL COLLECTED " +
          formatUsd(Number(data.total_collected_usd || 0)) +
          " · " +
          String(data.total_collected_count || 0) +
          " FEES · " +
          String(data.pending_count || 0) +
          " PENDING",
      );
    } catch (error) {
      setFeeStatusText(
        "FEE HISTORY UNAVAILABLE · " +
          String(error.message || "Sign in and retry"),
      );
    }
  }
  async function loadTradeHistory(token = authToken) {
    if (!token) {
      setTradeHistoryStatus(
        "Sign in with premium access to view trade history.",
      );
      return;
    }
    try {
      const r = await fetch(API_BASE + "/me/trades?limit=100", {
        headers: {
          Authorization: "Bearer " + token,
          Accept: "application/json",
        },
        cache: "no-store",
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || "Trade history unavailable");
      setTradeHistory(Array.isArray(d.items) ? d.items : []);
      setTradeHistoryStatus(
        "ACCOUNT SYNC · " + Number(d.count || 0) + " CONFIRMED TRADE RECORDS",
      );
    } catch (e) {
      setTradeHistoryStatus(String(e.message || "Trade history unavailable"));
    }
  }
  async function loadEvmStatus() {
    try {
      const response = await fetch(API_BASE + "/trading/evm/status", {
        headers: { Accept: "application/json" },
        cache: "no-store",
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.detail || "EVM execution status unavailable");
      setEvmStatus(data.chains || {});
    } catch (error) {
      setEvmStatus({});
      setEvmTradeStatus(
        "EVM EXECUTION STATUS UNAVAILABLE · " +
          String(error.message || "NOT CONFIGURED"),
      );
    }
  }
  async function openEvmTrade(side) {
    if (evmTradeBusy) return;
    if (TEST_MODE) {
      setEvmTradeStatus(
        "TRADING DISABLED IN THIS TEST BUILD · No wallet transaction will be signed or submitted.",
      );
      return;
    }
    if (!paid || !authToken) {
      setEvmTradeStatus(
        "Verified premium sign-in is required for Ethereum and BNB Chain trading.",
      );
      return;
    }
    const chain = evmChain === "bsc" ? "bsc" : "ethereum";
    const token = evmTokenAddress.trim();
    const chainState = evmStatus[chain];
    if (!chainState || !chainState.configured) {
      setEvmTradeStatus(
        "EVM EXECUTION NOT CONFIGURED FOR " +
          chain.toUpperCase() +
          " · " +
          String(
            chainState?.reason ||
              "Ask the operator to configure the fee wallet, RPC URL and 0x API key.",
          ),
      );
      return;
    }
    if (!/^0x[a-fA-F0-9]{40}$/.test(token)) {
      setEvmTradeStatus(
        "Enter a valid Ethereum or BNB Chain token contract address.",
      );
      return;
    }
    const amount =
      side === "BUY" ? Number(evmAmountUsd) : Number(evmTokenAmount);
    if (!(amount > 0) || !Number.isFinite(amount)) {
      setEvmTradeStatus(
        side === "BUY"
          ? "Enter a positive USD buy amount."
          : "Enter a positive token amount to sell.",
      );
      return;
    }
    if (side === "BUY" && amount > maxTradeUsd) {
      setEvmTradeStatus(
        "BUY BLOCKED · Your amount exceeds your saved per-trade maximum of " +
          formatUsd(maxTradeUsd) +
          ". Update your risk settings or lower the order amount.",
      );
      return;
    }
    if (!/^https?:\/\//i.test(EVM_TRADE_URL)) {
      setEvmTradeStatus(
        "EVM TRADE PAGE URL IS NOT CONFIGURED. Set EXPO_PUBLIC_EVM_TRADE_URL.",
      );
      return;
    }
    setEvmTradeBusy(true);
    setEvmTradeStatus("Creating a short-lived EVM handoff session…");
    setEvmFeeNotice("");
    try {
      const response = await fetch(API_BASE + "/me/trading/evm/handoff", {
        method: "POST",
        headers: {
          Authorization: "Bearer " + authToken,
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        body: JSON.stringify({
          chain,
          token_address: token,
          side,
          amount,
        }),
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Could not create an EVM trade session.",
        );
      const query =
        "code=" +
        encodeURIComponent(data.code) +
        "&chain=" +
        chain +
        "&token=" +
        encodeURIComponent(token) +
        "&side=" +
        side +
        "&amount=" +
        encodeURIComponent(String(amount)) +
        "&api=" +
        encodeURIComponent(API_BASE);
      const pageUrl =
        EVM_TRADE_URL + (EVM_TRADE_URL.includes("?") ? "&" : "?") + query;
      setEvmLastLink(pageUrl);
      setEvmFeeNotice(
        "1% HUNTX PLATFORM FEE · The trade page shows the exact fee amount and receiving wallet before your wallet approves the swap. The final fee uses confirmed on-chain values and is collected in a separate verified transfer. Failed, reverted or cancelled transactions are never charged.",
      );
      const metamaskUrl =
        "https://metamask.app.link/dapp/" +
        pageUrl.replace(/^https?:\/\//i, "");
      await Linking.openURL(metamaskUrl);
      setEvmTradeStatus(
        "Opened in MetaMask's wallet browser. Review the 1% fee, approve the swap in your own wallet, then approve the separate 1% fee transfer.",
      );
    } catch (error) {
      setEvmTradeStatus(
        String(error.message || "Could not open the EVM trade page."),
      );
    } finally {
      setEvmTradeBusy(false);
    }
  }
  async function executeWalletOrder(side, options = {}) {
    const orderMint = String(options.tokenMint || tradeTokenMint).trim();
    const buyAmountUsd =
      options.amountUsd != null
        ? Number(options.amountUsd)
        : Number(tradeAmountUsd);
    if (options.tokenMint) setTradeTokenMint(orderMint);
    if (TEST_MODE) {
      setTradeOrderStatus(
        "TRADING DISABLED IN THIS TEST BUILD · No wallet transaction will be signed or submitted.",
      );
      return;
    }
    if (!paid || !authToken) {
      setTradeOrderStatus("Verified premium sign-in is required for trading.");
      return;
    }
    if (!phantomSdkReady) {
      setTradeOrderStatus(
        "Wallet connection is not configured yet. HUNTX needs its Phantom SDK key from the Phantom developer portal.",
      );
      return;
    }
    if (!isLoggedIn || !phantom) {
      showLoginOptions();
      return;
    }
    if (!walletAddress) {
      setTradeOrderStatus("No Solana account was returned by Phantom.");
      return;
    }
    if (!/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(orderMint)) {
      setTradeOrderStatus("Enter a valid Solana token mint address.");
      return;
    }
    if (
      side === "BUY" &&
      (!(buyAmountUsd > 0) || !Number.isFinite(buyAmountUsd))
    ) {
      setTradeOrderStatus("Enter a positive USD buy amount.");
      return;
    }
    if (side === "BUY" && buyAmountUsd > maxTradeUsd) {
      setTradeOrderStatus(
        "BUY BLOCKED · Your amount exceeds your saved per-trade maximum of " +
          formatUsd(maxTradeUsd) +
          ". Update your risk settings or lower the order amount.",
      );
      return;
    }
    if (
      side === "SELL" &&
      (!(Number(tradeTokenAmount) > 0) ||
        !Number.isFinite(Number(tradeTokenAmount)))
    ) {
      setTradeOrderStatus("Enter a positive token amount to sell.");
      return;
    }
    setTradeOrderBusy(true);
    setTradeOrderStatus(
      "Checking account entitlement, wallet balance and server risk limits…",
    );
    let pendingRequestId = "";
    let executionSubmitted = false;
    try {
      const headers = {
        Authorization: "Bearer " + authToken,
        "Content-Type": "application/json",
        Accept: "application/json",
      };
      const orderResponse = await fetch(API_BASE + "/me/trading/order", {
        method: "POST",
        headers,
        body: JSON.stringify({
          wallet_address: walletAddress,
          token_mint: orderMint,
          side,
          amount_usd: side === "BUY" ? buyAmountUsd : undefined,
          token_amount: side === "SELL" ? Number(tradeTokenAmount) : undefined,
        }),
      });
      const order = await orderResponse.json();
      if (!orderResponse.ok)
        throw new Error(
          typeof order.detail === "string"
            ? order.detail
            : order.detail?.message || "Jupiter could not prepare this order.",
        );
      if (!order.transaction || !order.request_id)
        throw new Error("Jupiter did not return a signable transaction.");
      pendingRequestId = order.request_id;
      const orderFee = order.platform_fee || null;
      setTradeFeePreview(orderFee);
      setTradeFeeNotice("");
      const orderFeeText = orderFee
        ? " · 1% PLATFORM FEE" +
          (orderFee.fee_amount != null
            ? " ≈ " +
              String(Number(orderFee.fee_amount).toFixed(6)) +
              " " +
              String(orderFee.currency || "")
            : "") +
          (orderFee.fee_usd != null
            ? " (" + formatUsd(orderFee.fee_usd) + ")"
            : "") +
          " → " +
          String(orderFee.receiving_wallet || "NOT CONFIGURED").slice(0, 6) +
          "…" +
          String(orderFee.receiving_wallet || "").slice(-4)
        : "";
      setTradeOrderStatus(
        "REVIEW THE 1% PLATFORM FEE, THEN APPROVE THE SWAP IN PHANTOM. Nothing is sent until you approve it." +
          orderFeeText,
      );
      const unsigned = VersionedTransaction.deserialize(
        Buffer.from(order.transaction, "base64"),
      );
      const signed = await phantom.providers.solana.signTransaction(unsigned);
      const signedTransaction = Buffer.from(signed.serialize()).toString(
        "base64",
      );
      executionSubmitted = true;
      setTradeOrderStatus(
        "Wallet signed. Sending through Jupiter and waiting for on-chain confirmation…",
      );
      const executeResponse = await fetch(API_BASE + "/me/trading/execute", {
        method: "POST",
        headers,
        body: JSON.stringify({
          request_id: order.request_id,
          signed_transaction: signedTransaction,
        }),
      });
      const execution = await executeResponse.json();
      if (!executeResponse.ok)
        throw new Error(
          typeof execution.detail === "string"
            ? execution.detail
            : execution.detail?.message ||
              "Jupiter could not confirm this trade.",
        );
      const rec = execution.record || {};
      let feeState = "1% PLATFORM FEE PENDING";
      let feeNote = "";
      const pendingFee = rec.platform_fee || null;
      if (pendingFee && pendingFee.status === "COLLECTED") {
        feeState = "1% PLATFORM FEE COLLECTED";
      } else if (pendingFee && pendingFee.fee_transaction) {
        setTradeOrderStatus(
          "TRADE CONFIRMED ON-CHAIN · APPROVE THE SEPARATE 1% PLATFORM FEE TRANSACTION IN PHANTOM…",
        );
        try {
          const feeUnsigned = VersionedTransaction.deserialize(
            Buffer.from(pendingFee.fee_transaction, "base64"),
          );
          const feeSigned =
            await phantom.providers.solana.signTransaction(feeUnsigned);
          const feeCollectResponse = await fetch(
            API_BASE + "/me/trading/fees/collect",
            {
              method: "POST",
              headers,
              body: JSON.stringify({
                trade_id: rec.trade_id,
                signed_transaction: Buffer.from(feeSigned.serialize()).toString(
                  "base64",
                ),
              }),
            },
          );
          const feeCollect = await feeCollectResponse.json();
          if (!feeCollectResponse.ok)
            throw new Error(
              typeof feeCollect.detail === "string"
                ? feeCollect.detail
                : "Platform fee transaction was not confirmed.",
            );
          const collectedFee = feeCollect.platform_fee || {};
          if (collectedFee.status === "COLLECTED") {
            feeState = "1% PLATFORM FEE COLLECTED";
            setTradeFeePreview(collectedFee);
          } else {
            feeState = "1% PLATFORM FEE PENDING";
          }
        } catch (feeError) {
          feeState = "1% PLATFORM FEE PENDING";
          feeNote =
            " · Fee not collected yet: " +
            String(feeError.message || "approval not completed");
        }
      } else if (pendingFee && pendingFee.status === "NOT_CONFIGURED") {
        feeState = "1% PLATFORM FEE NOT CONFIGURED";
        feeNote = " · No fee was claimed as collected.";
      }
      setTradeFeeNotice(feeState + feeNote);
      setTradeOrderStatus(
        "CONFIRMED ON-CHAIN · " +
          String(rec.side || side) +
          " " +
          String(rec.quantity || "") +
          " " +
          String(order.token_symbol || "TOKEN") +
          " · " +
          String(rec.tx_signature || "").slice(0, 12) +
          "… · " +
          feeState +
          feeNote,
      );
      setTradeTokenAmount("");
      await sendLocalAlert(
        "HUNTX trade confirmed",
        String(rec.side || side) +
          " " +
          String(order.token_symbol || "TOKEN") +
          " was confirmed on Solana. " +
          feeState +
          feeNote,
      );
      await loadTradeHistory(authToken);
      await loadMyFees(authToken);
      await loadFeeStatus();
    } catch (error) {
      if (pendingRequestId && !executionSubmitted) {
        try {
          await fetch(API_BASE + "/me/trading/cancel", {
            method: "POST",
            headers: {
              Authorization: "Bearer " + authToken,
              "Content-Type": "application/json",
              Accept: "application/json",
            },
            body: JSON.stringify({ request_id: pendingRequestId }),
          });
        } catch (cancelError) {}
      }
      setTradeOrderStatus(
        String(
          error.message ||
            "Order cancelled or failed. No unverified trade was recorded.",
        ),
      );
    } finally {
      setTradeOrderBusy(false);
    }
  }
  async function refreshLiveSignals() {
    if (!paid) {
      setSignalStatus(
        "Full live signal feed and history require premium. Trial members receive two daily high-priority recommendations at 10:00 AM and 7:00 PM local time.",
      );
      return;
    }
    if (signalBusy) return;
    setSignalBusy(true);
    setSignalStatus("Scanning real market candles for technical setups…");
    try {
      const response = await fetch(
        API_BASE +
          "/crawler/signals/live?limit=12&timeframe=" +
          encodeURIComponent(signalTimeframe) +
          "",
        {
          headers: {
            Accept: "application/json",
            Authorization: "Bearer " + authToken,
          },
          cache: "no-store",
        },
      );
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.detail || "Signal scan unavailable");
      setLiveSignals(Array.isArray(data.signals) ? data.signals : []);
      if (Array.isArray(data.signals) && data.signals.length) {
        const ids = data.signals.map(
          (item) =>
            String(item.id) +
            ":" +
            String(item.setup) +
            ":" +
            String(item.candleTime || ""),
        );
        const priorRaw = await AsyncStorage.getItem(
          "huntx_last_signal_alert_ids",
        );
        const prior = new Set(priorRaw ? JSON.parse(priorRaw) : []);
        const fresh = data.signals.filter(
          (item, index) => !prior.has(ids[index]),
        );
        await AsyncStorage.setItem(
          "huntx_last_signal_alert_ids",
          JSON.stringify(ids),
        );
        if (fresh.length)
          await sendLocalAlert(
            "HUNTX · " + fresh.length + " new signal(s)",
            fresh
              .slice(0, 3)
              .map(
                (item) =>
                  (item.symbol || "Token") +
                  " " +
                  (item.setup === "LONG_SETUP" ? "LONG SETUP" : "EXIT SETUP"),
              )
              .join(" · "),
          );
      }
      const signalItems = (Array.isArray(data.signals) ? data.signals : []).map(
        (item) => ({
          ...item,
          id:
            String(item.id) +
            ":" +
            String(item.setup) +
            ":" +
            String(item.candleTime || data.scannedAt || Date.now()),
          referencePrice: Number(item.priceUsd) || null,
          detectedAt: data.scannedAt || new Date().toISOString(),
        }),
      );
      if (signalItems.length) {
        const saved = await fetch(API_BASE + "/me/signals/history", {
          method: "POST",
          headers: {
            Authorization: "Bearer " + authToken,
            "Content-Type": "application/json",
            Accept: "application/json",
          },
          body: JSON.stringify({ items: signalItems }),
        });
        const sd = await saved.json();
        if (!saved.ok)
          throw new Error(sd.detail || "Could not save signal history");
      }
      await loadSignalHistory(authToken);
      setSignalStatus(
        "LIVE " +
          signalTimeframe.toUpperCase() +
          " SCAN · " +
          Number(data.scannedCandidates || 0) +
          " CANDIDATES · " +
          Number(data.count || 0) +
          " SETUPS · AUTO-REFRESH 5 MIN",
      );
    } catch (error) {
      setLiveSignals([]);
      setSignalStatus(String(error.message || "Signal scan unavailable"));
    } finally {
      setSignalBusy(false);
    }
  }

  async function searchGlobal() {
    if (!allowed) {
      setGlobalStatus(
        "Your 10-day trial has ended. Subscribe to restore global search.",
      );
      return;
    }
    const query = globalQuery.trim();
    if (query.length < 2) {
      setGlobalStatus("Enter at least two characters.");
      return;
    }
    setGlobalBusy(true);
    setGlobalStatus(
      "Searching token markets, public X posts and wallet records…",
    );
    setGlobalResults([]);
    const results = [];
    try {
      const jobs = await Promise.allSettled([
        fetch(
          API_BASE +
            "/crawler/search?q=" +
            encodeURIComponent(query) +
            "&chain=all&limit=30",
        ).then(async (r) => {
          const d = await r.json();
          if (!r.ok) throw new Error(d.detail || "Token search unavailable");
          return d.tokens || [];
        }),
        fetch(
          API_BASE +
            "/crawler/x-search?q=" +
            encodeURIComponent(query) +
            "&limit=15",
        ).then(async (r) => {
          const d = await r.json();
          if (!r.ok) throw new Error(d.detail || "X search unavailable");
          return d.posts || [];
        }),
      ]);
      if (jobs[0].status === "fulfilled")
        results.push(
          ...jobs[0].value.map((t) => ({
            ...t,
            type: "TOKEN",
            source: "LIVE TOKEN MARKET",
          })),
        );
      if (jobs[1].status === "fulfilled")
        results.push(
          ...jobs[1].value.map((p) => ({
            ...p,
            type: "X POST",
            source: "PUBLIC X",
          })),
        );
      if (/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(query)) {
        const r = await fetch(
          API_BASE + "/wallet/solana/" + encodeURIComponent(query),
        );
        const d = await r.json();
        if (r.ok)
          results.unshift({
            ...d,
            type: "WALLET",
            source: "SOLANA PUBLIC RPC",
          });
      }
      setGlobalResults(results);
      setGlobalStatus(
        "GLOBAL SEARCH · " +
          results.length +
          " RESULTS · " +
          jobs.filter((j) => j.status === "fulfilled").length +
          " LIVE SOURCES",
      );
      if (!results.length)
        setGlobalStatus(
          "No matching public records returned. " +
            jobs
              .filter((j) => j.status === "rejected")
              .map((j) => String(j.reason?.message || j.reason))
              .join(" · "),
        );
    } catch (error) {
      setGlobalStatus(
        "GLOBAL SEARCH ERROR · " + String(error.message || error),
      );
    } finally {
      setGlobalBusy(false);
    }
  }

  async function searchX() {
    if (!allowed) {
      setXStatus(
        "Your 10-day trial has ended. Subscribe to restore X research.",
      );
      return;
    }
    const query = xQuery.trim();
    if (query.length < 2) {
      setXStatus("Enter at least two characters.");
      return;
    }
    setXBusy(true);
    setXStatus("Searching recent public X posts…");
    try {
      const response = await fetch(
        API_BASE +
          "/crawler/x-search?q=" +
          encodeURIComponent(query) +
          "&limit=20",
      );
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "X search unavailable");
      setXPosts(data.posts || []);
      setXStatus("LIVE X SEARCH · " + (data.count || 0) + " POSTS");
    } catch (error) {
      setXPosts([]);
      setXStatus(String(error.message || "X search unavailable"));
    } finally {
      setXBusy(false);
    }
  }
  function setTokens(rows) {
    const normalized = (Array.isArray(rows) ? rows : []).map((token) => ({
      ...token,
      pool:
        token.pool ||
        token.pairAddress ||
        token.poolAddress ||
        token.pair_address ||
        null,
    }));
    setCrawlerTokens(normalized);
  }

  async function scanSpider(modeOverride) {
    const activeMode = modeOverride || marketMode;
    if (!allowed) {
      setCrawlerStatus(
        "Your 10-day trial has ended. Subscribe to restore spider search.",
      );
      return;
    }
    if (crawlerBusy) return;
    setCrawlerBusy(true);
    setCrawlerStatus("Connecting to HUNTX live discovery API…");
    const controller = new AbortController(),
      timeout = setTimeout(() => controller.abort(), 45000);
    try {
      const base = API_BASE + "/crawler/";
      const url = spiderQuery.trim()
        ? base +
          "search?q=" +
          encodeURIComponent(spiderQuery.trim()) +
          "&chain=all&limit=80"
        : activeMode === "new"
          ? base + "new-launches?limit=80&chain=all&max_age_hours=24"
          : base + "scan?limit=80&chain=all";
      const response = await fetch(url, {
        headers: { Accept: "application/json" },
        signal: controller.signal,
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.detail || "Crawler API HTTP " + response.status);
      if (data.ok === false)
        throw new Error(data.detail || "No public discovery feeds responded");
      const rows = Array.isArray(data.tokens) ? data.tokens : [];
      setTokens(rows);
      setCrawlerStatus(
        "LIVE " +
          (spiderQuery.trim() ? "TOKEN SEARCH" : "MULTI-CHAIN SCAN") +
          " · " +
          rows.length +
          " TOKENS · " +
          (data.sourceCount ?? "") +
          " FEEDS · " +
          (data.durationMs ?? "") +
          "ms",
      );
    } catch (error) {
      const message =
        error.name === "AbortError"
          ? "API request timed out after 45 seconds"
          : String(error.message || "Unknown crawler error");
      setCrawlerStatus("CRAWLER ERROR · " + message);
    } finally {
      clearTimeout(timeout);
      setCrawlerBusy(false);
    }
  }

  useEffect(() => {
    if (!selectedToken) {
      setChartCandles([]);
      setChartStatus("");
      return;
    }
    let active = true;
    setChartCandles([]);
    setChartStatus("Loading real " + selectedTimeframe + " OHLCV candles…");
    const pool =
      selectedToken.pool ||
      selectedToken.pairAddress ||
      selectedToken.poolAddress;
    if (!pool) {
      setChartStatus(
        "No indexed liquidity pool is available for this token yet.",
      );
      return () => {
        active = false;
      };
    }
    const url =
      API_BASE +
      "/crawler/chart/" +
      encodeURIComponent(selectedToken.chainId) +
      "/" +
      encodeURIComponent(pool) +
      "?timeframe=" +
      encodeURIComponent(selectedTimeframe) +
      "&limit=120";
    const controller = new AbortController(),
      timeout = setTimeout(() => controller.abort(), 25000);
    fetch(url, {
      headers: { Accept: "application/json" },
      cache: "no-store",
      signal: controller.signal,
    })
      .then(async (response) => {
        const data = await response.json();
        if (!response.ok)
          throw new Error(data.detail || "Chart feed HTTP " + response.status);
        return data;
      })
      .then((data) => {
        if (!active) return;
        const rows = (data.candles || []).filter((c) =>
          [c.open, c.high, c.low, c.close].every((v) =>
            Number.isFinite(Number(v)),
          ),
        );
        setChartCandles(rows);
        setChartStatus(
          rows.length
            ? "REAL " +
                selectedTimeframe.toUpperCase() +
                " HISTORY · " +
                rows.length +
                " CANDLES"
            : "No completed " +
                selectedTimeframe +
                " candle history is available for this pool yet.",
        );
      })
      .catch((error) => {
        if (active)
          setChartStatus(
            error.name === "AbortError"
              ? "Chart request timed out after 25 seconds"
              : String(error.message || "Historical chart feed unavailable."),
          );
      })
      .finally(() => clearTimeout(timeout));
    return () => {
      active = false;
      clearTimeout(timeout);
      controller.abort();
    };
  }, [selectedToken, selectedTimeframe]);
  useEffect(() => {
    if (!allowed) return;
    scanSpider();
    const timer = setInterval(() => {
      if (!spiderQuery.trim()) scanSpider();
    }, 90000);
    return () => clearInterval(timer);
  }, [allowed]);
  useEffect(() => {
    if (!selectedToken) return;
    const subscription = BackHandler.addEventListener(
      "hardwareBackPress",
      () => {
        setSelectedToken(null);
        setChartCandles([]);
        setChartStatus("");
        return true;
      },
    );
    return () => subscription.remove();
  }, [selectedToken]);
  useEffect(() => {
    const subscription = BackHandler.addEventListener(
      "hardwareBackPress",
      () => {
        if (authOpen) {
          setAuthOpen(false);
          return true;
        }
        if (selectedTrade) {
          setSelectedTrade(null);
          return true;
        }
        if (
          ["alerts", "account", "twitter", "global", "home"].includes(activeTab)
        ) {
          setActiveTab("market");
          return true;
        }
        return false;
      },
    );
    return () => subscription.remove();
  }, [authOpen, selectedTrade, activeTab]);
  const chartMarkers = (() => {
    if (!selectedToken || !chartCandles.length) return [];
    const mint = String(selectedToken.tokenAddress || "");
    const chain = String(selectedToken.chainId || "");
    if (!mint) return [];
    const times = chartCandles.map((c) => candleTimeMs(c.time));
    const valid = times.filter((t) => Number.isFinite(t)).sort((a, b) => a - b);
    if (!valid.length) return [];
    const gaps = valid
      .slice(1)
      .map((t, i) => t - valid[i])
      .filter((g) => g > 0)
      .sort((a, b) => a - b);
    const spacing = gaps.length ? gaps[Math.floor(gaps.length / 2)] : 3600000;
    const tolerance = Math.max(spacing * 1.5, 1);
    const raw = [];
    (tradeHistory || []).forEach((t) => {
      if (
        String(t.token_address || "") !== mint ||
        String(t.chain_id || "") !== chain
      )
        return;
      const opened = candleTimeMs(t.opened_at || t.created_at);
      if (Number(t.entry_price) > 0 && Number.isFinite(opened))
        raw.push({
          ms: opened,
          price: Number(t.entry_price),
          label: "▲ BUY",
          color: "#00F5A0",
        });
      const closed = candleTimeMs(t.closed_at);
      if (Number(t.exit_price) > 0 && Number.isFinite(closed))
        raw.push({
          ms: closed,
          price: Number(t.exit_price),
          label: "▼ SELL",
          color: "#FF3B6B",
        });
    });
    (signalHistory || []).forEach((sig) => {
      if (
        String(sig.token_address || "") !== mint ||
        String(sig.chain_id || "") !== chain
      )
        return;
      const detected = candleTimeMs(sig.detected_at || sig.created_at);
      if (Number(sig.reference_price) > 0 && Number.isFinite(detected))
        raw.push({
          ms: detected,
          price: Number(sig.reference_price),
          label:
            sig.setup === "EXIT_SETUP" ? "⚑ EXIT SIGNAL" : "⚡ LONG SIGNAL",
          color: "#F59E0B",
        });
    });
    return raw
      .filter(
        (m) =>
          m.ms >= valid[0] - tolerance &&
          m.ms <= valid[valid.length - 1] + tolerance,
      )
      .map((m) => {
        let index = 0;
        let best = Infinity;
        times.forEach((t, i) => {
          if (!Number.isFinite(t)) return;
          const diff = Math.abs(t - m.ms);
          if (diff < best) {
            best = diff;
            index = i;
          }
        });
        return { ...m, index };
      });
  })();
  return (
    <SafeAreaView style={s.root}>
      <View style={{ flex: 1, minHeight: 0 }}>
        <ScrollView
          horizontal={false}
          directionalLockEnabled={true}
          nestedScrollEnabled={true}
          showsHorizontalScrollIndicator={false}
          contentContainerStyle={[
            s.pad,
            { width: "100%", alignSelf: "stretch" },
          ]}
        >
          <View style={s.topHeader}>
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
          </View>
          <Text style={s.pageKicker}>
            {
              {
                home: "RADAR · LIVE SPIDER FEED",
                market: "RADAR · MARKET & RESEARCH",
                wallet: "WALLET",
                twitter: "RADAR · X RESEARCH",
                global: "RADAR · GLOBAL SEARCH",
                signals: "SIGNALS",
                auto: "AUTO · AUTOMATED TRADING",
                assistant: "SPIDER AI",
                account: "ACCOUNT",
                alerts: "ALERTS",
              }[activeTab]
            }
          </Text>
          {activeTab === "home" && (
            <>
              <View style={s.hero}>
                <Text style={s.h1}>Your on-chain radar.</Text>
                <Text style={s.muted}>
                  Your original HUNTX crawler traces real discovery records from
                  live public sources. No demo activity or fabricated findings.
                </Text>
                <SpiderRadar
                  tokens={crawlerTokens}
                  height={420}
                  status={crawlerStatus}
                  busy={crawlerBusy}
                />
                <Text style={s.scanStatus}>{crawlerStatus}</Text>
                <Text style={s.h2}>AI Spider Search Engine</Text>
                <Text style={s.muted}>
                  Search new launches and indexed memecoins across supported
                  chains. The crawler follows returned records and highlights
                  evidence from public market feeds.
                </Text>
                <View style={s.searchRow}>
                  <TextInput
                    value={spiderQuery}
                    onChangeText={setSpiderQuery}
                    placeholder="Search ticker, token or contract"
                    placeholderTextColor="#64748B"
                    style={[s.input, { flex: 1, marginBottom: 0 }]}
                  />
                  <Pressable
                    style={[s.scanButton, crawlerBusy && { opacity: 0.55 }]}
                    disabled={crawlerBusy}
                    onPress={scanSpider}
                  >
                    <Text style={s.btnText}>{crawlerBusy ? "…" : "SCAN"}</Text>
                  </Pressable>
                </View>
                <Text style={s.scanStatus}>{crawlerStatus}</Text>
                {crawlerTokens.slice(0, 12).map((t, i) => {
                  const key =
                    String(t.chainId) + ":" + String(t.pairAddress || "");
                  const result = backtestResults[key];
                  return (
                    <View key={(t.chainId || "") + ":" + (t.tokenAddress || i)}>
                      <Pressable
                        style={s.tokenRow}
                        onPress={() => t.url && Linking.openURL(t.url)}
                      >
                        <View style={s.tokenLogo}>
                          {t.logo ? (
                            <Image
                              source={{ uri: t.logo }}
                              style={{
                                width: 34,
                                height: 34,
                                borderRadius: 17,
                              }}
                            />
                          ) : (
                            <Text style={s.check}>✦</Text>
                          )}
                        </View>
                        <View style={{ flex: 1 }}>
                          <Text style={s.feature}>
                            {t.symbol || t.name || "Unknown token"}
                          </Text>
                          <Text style={s.mutedSmall}>
                            {t.chainId || "Chain"} ·{" "}
                            {t.ageMinutes == null
                              ? "Age unknown"
                              : t.ageMinutes + "m old"}{" "}
                            · {t.marketRiskLevel || "unrated"} · score{" "}
                            {t.opportunityScore ?? "—"}/100
                          </Text>
                        </View>
                        <View style={{ alignItems: "flex-end" }}>
                          <Text
                            style={{
                              color:
                                Number(t.change24h) >= 0
                                  ? "#00F5A0"
                                  : "#FF3B6B",
                              fontWeight: "800",
                            }}
                          >
                            {t.change24h == null
                              ? "NEW"
                              : (Number(t.change24h) >= 0 ? "+" : "") +
                                Number(t.change24h).toFixed(1) +
                                "%"}
                          </Text>
                          <Text style={s.mutedSmall}>
                            Liq{" "}
                            {t.liquidityUsd
                              ? "$" + Number(t.liquidityUsd).toLocaleString()
                              : "—"}
                          </Text>
                        </View>
                      </Pressable>
                      <Pressable
                        onPress={() => runTokenBacktest(t)}
                        style={{
                          alignSelf: "flex-end",
                          paddingVertical: 6,
                          paddingHorizontal: 10,
                        }}
                      >
                        <Text
                          style={{
                            color: "#00D9F5",
                            fontSize: 10,
                            fontWeight: "900",
                          }}
                        >
                          {backtestBusy[key]
                            ? "TESTING…"
                            : "RUN HISTORICAL BACKTEST"}
                        </Text>
                      </Pressable>
                      {result && (
                        <View
                          style={{
                            padding: 10,
                            backgroundColor: "#0E0E16",
                            borderRadius: 10,
                            marginBottom: 8,
                          }}
                        >
                          {typeof result === "string" ? (
                            <Text style={s.mutedSmall}>{result}</Text>
                          ) : (
                            <>
                              <Text style={s.feature}>
                                Historical {result.timeframe} ·{" "}
                                {result.strategy}
                              </Text>
                              <Text style={s.mutedSmall}>
                                Trades {result.trades} · Wins {result.wins} ·
                                Losses {result.losses}
                              </Text>
                              <Text style={s.mutedSmall}>
                                Win rate {result.winRatePct}% · Loss rate{" "}
                                {result.lossRatePct}%
                              </Text>
                              <Text style={s.mutedSmall}>
                                Net {result.netReturnPct}% · Max drawdown{" "}
                                {result.maxDrawdownPct}% · Profit factor{" "}
                                {result.profitFactor}
                              </Text>
                              <Text style={s.mutedSmall}>
                                {result.disclaimer}
                              </Text>
                            </>
                          )}
                        </View>
                      )}
                    </View>
                  );
                })}
                {!crawlerTokens.length && !crawlerBusy && (
                  <Text style={s.mutedSmall}>
                    No tokens returned yet. Retry the scan.
                  </Text>
                )}
                <Text style={s.mutedSmall}>
                  Public discovery feed only. Token listings are not safety
                  certification or investment advice.
                </Text>
              </View>
            </>
          )}
          {activeTab === "market" && (
            <>
              <View style={s.hero}>
                <View style={s.radarBar}>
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
                        style={[
                          s.input,
                          { flex: 1, marginTop: 0, marginBottom: 0 },
                        ]}
                      />
                    )}
                    {radarSearchMode === "wallets" && (
                      <TextInput
                        value={walletAddress}
                        onChangeText={setWalletAddress}
                        autoCapitalize="none"
                        placeholder="Public Solana wallet address"
                        placeholderTextColor={C.muted}
                        style={[
                          s.input,
                          { flex: 1, marginTop: 0, marginBottom: 0 },
                        ]}
                      />
                    )}
                    {radarSearchMode === "x" && (
                      <TextInput
                        value={xQuery}
                        onChangeText={setXQuery}
                        placeholder="Search recent public X posts"
                        placeholderTextColor={C.muted}
                        style={[
                          s.input,
                          { flex: 1, marginTop: 0, marginBottom: 0 },
                        ]}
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
                          (radarSearchMode === "x" && xBusy)) && {
                          opacity: 0.5,
                        },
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
                        SOL balance ·{" "}
                        {Number(walletData.solBalance || 0).toFixed(4)} · Tokens
                        · {walletData.tokenCount ?? "—"} · Value ·{" "}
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
                        <Text style={s.linkText}>
                          OPEN FULL WALLET RESEARCH →
                        </Text>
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
                            {p.source || "X"} ·{" "}
                            {p.createdAt || p.time || "time unavailable"}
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
                <Text style={s.h2}>LIVE TOKEN MARKET</Text>
                <Text style={s.muted}>
                  Live multi-chain memecoin bubbles from public DEX discovery
                  feeds. Tap any coin to inspect its market data and real
                  historical candles.
                </Text>
                <SpiderRadar
                  tokens={crawlerTokens}
                  mode="token"
                  status={crawlerStatus}
                  busy={crawlerBusy}
                />
                <View style={s.searchRow}>
                  <TextInput
                    value={spiderQuery}
                    onChangeText={setSpiderQuery}
                    placeholder="Search token / contract"
                    placeholderTextColor="#64748B"
                    style={[
                      s.input,
                      { flex: 1, marginBottom: 0, marginTop: 10 },
                    ]}
                  />
                  <Pressable
                    style={[s.scanButton, crawlerBusy && { opacity: 0.55 }]}
                    disabled={crawlerBusy}
                    onPress={scanSpider}
                  >
                    <Text style={s.btnText}>{crawlerBusy ? "…" : "SCAN"}</Text>
                  </Pressable>
                </View>
                <View
                  style={{ flexDirection: "row", gap: 7, marginVertical: 12 }}
                >
                  {[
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
                      }}
                      style={{
                        flex: 1,
                        minWidth: 0,
                        paddingVertical: 10,
                        paddingHorizontal: 3,
                        borderRadius: 13,
                        borderWidth: 1,
                        borderColor:
                          marketMode === mode ? "#7C3AED" : "#1F1F2E",
                        backgroundColor:
                          marketMode === mode ? "#7C3AED" : "#0E0E16",
                        alignItems: "center",
                        justifyContent: "center",
                        shadowColor: marketMode === mode ? "#7C3AED" : "#000",
                        shadowOpacity: marketMode === mode ? 0.35 : 0,
                        shadowRadius: 8,
                        elevation: marketMode === mode ? 2 : 0,
                      }}
                    >
                      <Text
                        numberOfLines={1}
                        adjustsFontSizeToFit
                        style={{
                          fontSize: 9,
                          fontWeight: "900",
                          color: marketMode === mode ? "#04101f" : "#64748B",
                        }}
                      >
                        {label}
                      </Text>
                    </Pressable>
                  ))}
                </View>
                <View
                  style={{
                    flexDirection: "row",
                    flexWrap: "wrap",
                    justifyContent: "center",
                    gap: 9,
                    minHeight: 95,
                  }}
                >
                  {marketRows
                    .slice()
                    .sort((a, b) =>
                      marketMode === "gain"
                        ? Number(b.change24h) - Number(a.change24h)
                        : marketMode === "loss"
                          ? Number(a.change24h) - Number(b.change24h)
                          : Number(a.ageMinutes ?? 999999) -
                            Number(b.ageMinutes ?? 999999),
                    )
                    .map((t, i) => {
                      const selected =
                        selectedToken &&
                        selectedToken.chainId === t.chainId &&
                        selectedToken.tokenAddress === t.tokenAddress;
                      const positive = Number(t.change24h) >= 0;
                      const tone =
                        marketMode === "loss"
                          ? "#FF3B6B"
                          : marketMode === "new"
                            ? "#00D9F5"
                            : "#00F5A0";
                      return (
                        <Pressable
                          key={
                            String(t.chainId) +
                            ":" +
                            String(t.tokenAddress || i)
                          }
                          onPress={() => {
                            setSelectedToken(t);
                            setSelectedTimeframe("1h");
                            if (authToken) {
                              loadTradeHistory(authToken);
                              loadSignalHistory(authToken);
                            }
                          }}
                          style={{
                            width: 68,
                            height: 68,
                            borderRadius: 34,
                            borderWidth: selected ? 2.5 : 1.5,
                            borderColor: selected ? "#F8FAFC" : tone,
                            backgroundColor: "#0E0E16",
                            alignItems: "center",
                            justifyContent: "center",
                            padding: 4,
                            shadowColor: tone,
                            shadowOpacity: 0.72,
                            shadowRadius: 11,
                            elevation: 5,
                          }}
                        >
                          {t.logo ? (
                            <Image
                              source={{ uri: t.logo }}
                              style={{
                                width: 25,
                                height: 25,
                                borderRadius: 13,
                                marginBottom: 2,
                              }}
                            />
                          ) : (
                            <Text style={{ color: "#00D9F5", fontSize: 18 }}>
                              ✦
                            </Text>
                          )}
                          <Text
                            numberOfLines={1}
                            style={{
                              color: "#F8FAFC",
                              fontSize: 10,
                              fontWeight: "900",
                              maxWidth: 60,
                            }}
                          >
                            {t.symbol || t.name || "TOKEN"}
                          </Text>
                          <Text
                            style={{
                              color:
                                t.isNew && marketMode === "new"
                                  ? "#00D9F5"
                                  : positive
                                    ? "#00F5A0"
                                    : "#FF3B6B",
                              fontSize: 9,
                              fontWeight: "900",
                            }}
                          >
                            {marketMode === "new" && t.isNew
                              ? "NEW"
                              : (positive ? "+" : "") +
                                Number(t.change24h || 0).toFixed(1) +
                                "%"}
                          </Text>
                        </Pressable>
                      );
                    })}
                  {!marketRows.length && (
                    <Text style={s.mutedSmall}>
                      {crawlerTokens.length
                        ? "No verified tokens match this market section yet. Try another section or refresh the scan."
                        : "Waiting for the first live market scan. Use SCAN above to retry."}
                    </Text>
                  )}
                </View>
                {selectedToken && (
                  <View
                    style={{
                      marginTop: 16,
                      padding: 12,
                      borderRadius: 13,
                      borderWidth: 1,
                      borderColor: "#1F1F2E",
                      backgroundColor: "#06060A",
                    }}
                  >
                    <View
                      style={{
                        flexDirection: "row",
                        alignItems: "center",
                        gap: 9,
                      }}
                    >
                      {selectedToken.logo ? (
                        <Image
                          source={{ uri: selectedToken.logo }}
                          style={{ width: 38, height: 38, borderRadius: 19 }}
                        />
                      ) : null}
                      <View style={{ flex: 1 }}>
                        <Text style={s.feature}>
                          {selectedToken.symbol || selectedToken.name}
                        </Text>
                        <Text style={s.mutedSmall}>
                          {selectedToken.chainId} ·{" "}
                          {selectedToken.name || "Token"}
                        </Text>
                      </View>
                      <Pressable onPress={() => setSelectedToken(null)}>
                        <Text style={{ color: "#00D9F5", fontWeight: "900" }}>
                          CLOSE ✕
                        </Text>
                      </Pressable>
                    </View>
                    <Text style={[s.mutedSmall, { marginTop: 8 }]}>
                      Price{" "}
                      {selectedToken.priceUsd
                        ? "$" + Number(selectedToken.priceUsd).toPrecision(7)
                        : "Not indexed"}{" "}
                      · 24h{" "}
                      {selectedToken.change24h == null
                        ? "—"
                        : Number(selectedToken.change24h).toFixed(2) + "%"}{" "}
                      · Liquidity{" "}
                      {selectedToken.liquidityUsd
                        ? "$" +
                          Number(selectedToken.liquidityUsd).toLocaleString()
                        : "—"}
                    </Text>
                    <View
                      style={{
                        flexDirection: "row",
                        flexWrap: "wrap",
                        gap: 5,
                        marginTop: 12,
                      }}
                    >
                      {["1m", "5m", "15m", "30m", "1h", "4h", "12h", "1d"].map(
                        (frame) => (
                          <Pressable
                            key={frame}
                            onPress={() => setSelectedTimeframe(frame)}
                            style={{
                              paddingVertical: 7,
                              paddingHorizontal: 10,
                              borderRadius: 7,
                              borderWidth: 1,
                              borderColor:
                                selectedTimeframe === frame
                                  ? "#7C3AED"
                                  : "#1F1F2E",
                              backgroundColor:
                                selectedTimeframe === frame
                                  ? "#7C3AED"
                                  : "#0E0E16",
                            }}
                          >
                            <Text
                              style={{
                                color: "#F8FAFC",
                                fontSize: 10,
                                fontWeight: "900",
                              }}
                            >
                              {frame}
                            </Text>
                          </Pressable>
                        ),
                      )}
                    </View>
                    <Text style={[s.scanStatus, { marginTop: 8 }]}>
                      {chartStatus}
                    </Text>
                    <View style={s.chartTools}>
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
                    >
                      {chartCandles.length === 0 ? (
                        <View
                          style={{
                            height: 100,
                            alignItems: "center",
                            justifyContent: "center",
                            paddingHorizontal: 12,
                          }}
                        >
                          <Text
                            style={{
                              color: "#00D9F5",
                              fontSize: 11,
                              fontWeight: "800",
                              textAlign: "center",
                            }}
                          >
                            {chartStatus ||
                              "Select a token to load its real chart"}
                          </Text>
                          <Text
                            style={{
                              color: "#64748B",
                              fontSize: 9,
                              textAlign: "center",
                              marginTop: 7,
                            }}
                          >
                            Candles appear here when the selected pool has
                            historical OHLCV data.
                          </Text>
                        </View>
                      ) : (
                        <ScrollView
                          horizontal
                          nestedScrollEnabled={true}
                          showsHorizontalScrollIndicator={true}
                          style={{ height: 116 }}
                          contentContainerStyle={{
                            alignItems: "stretch",
                            paddingHorizontal: 5,
                          }}
                        >
                          {chartCandles.map((c, i, visible) => {
                            const high = Math.max(
                                ...visible.map((x) => Number(x.high)),
                              ),
                              low = Math.min(
                                ...visible.map((x) => Number(x.low)),
                              ),
                              span =
                                high - low ||
                                Math.max(Math.abs(high) * 0.01, 1e-12),
                              y = (v) => 108 - ((Number(v) - low) / span) * 100,
                              top = Math.min(y(c.open), y(c.close)),
                              body = Math.max(
                                2,
                                Math.abs(y(c.open) - y(c.close)),
                              ),
                              color =
                                Number(c.close) >= Number(c.open)
                                  ? "#00F5A0"
                                  : "#FF3B6B";
                            return (
                              <View
                                key={String(c.time || i)}
                                style={{
                                  width: chartZoom * 2.4,
                                  position: "relative",
                                  height: 110,
                                }}
                              >
                                <View
                                  style={{
                                    position: "absolute",
                                    left: "48%",
                                    top: y(c.high),
                                    height: Math.max(1, y(c.low) - y(c.high)),
                                    width: 1.3,
                                    backgroundColor: color,
                                  }}
                                />
                                <View
                                  style={{
                                    position: "absolute",
                                    left: "20%",
                                    top,
                                    height: body,
                                    width: "60%",
                                    backgroundColor: color,
                                    borderRadius: 1,
                                  }}
                                />
                                {chartMarkers
                                  .filter((m) => m.index === i)
                                  .map((m, mi) => (
                                    <View
                                      key={m.label + mi}
                                      pointerEvents="none"
                                      style={{
                                        position: "absolute",
                                        left: -4,
                                        right: -4,
                                        top: Math.max(
                                          0,
                                          Math.min(96, y(m.price) - 8),
                                        ),
                                        alignItems: "center",
                                      }}
                                    >
                                      <Text
                                        style={{
                                          color: m.color,
                                          fontSize: 7,
                                          fontWeight: "900",
                                          backgroundColor: "#06060A",
                                          paddingHorizontal: 1,
                                        }}
                                      >
                                        {m.label}
                                      </Text>
                                    </View>
                                  ))}
                              </View>
                            );
                          })}
                        </ScrollView>
                      )}
                    </View>
                    <Text style={s.mutedSmall}>
                      Markers: green ▲ buy and red ▼ sell come from your
                      confirmed trade records. Amber signals come from your
                      saved signal history. No marker is drawn without a
                      matching record in the candle time range.
                    </Text>
                    <Text style={s.mutedSmall}>
                      Real OHLCV data from the public market-data provider.
                      Missing history is shown as unavailable; no candles are
                      fabricated.
                    </Text>
                    <Text style={s.mutedSmall}>
                      Pool:{" "}
                      {String(
                        selectedToken.pool ||
                          selectedToken.pairAddress ||
                          "Not supplied",
                      )}
                    </Text>
                  </View>
                )}
                <Text style={[s.mutedSmall, { marginTop: 10 }]}>
                  Source data may be incomplete or delayed. Market bubbles are
                  discovery indicators, not investment recommendations.
                </Text>
              </View>
            </>
          )}
          {activeTab === "wallet" && (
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
                  <Pressable
                    onPress={async () => {
                      try {
                        await Share.share({
                          message: String(spiderWallet.address || ""),
                        });
                      } catch (error) {
                        setSpiderWalletStatus(
                          "Could not open the device share sheet.",
                        );
                      }
                    }}
                    style={[
                      s.button,
                      {
                        marginTop: 8,
                        backgroundColor: "#141420",
                        borderColor: "#1F1F2E",
                      },
                    ]}
                  >
                    <Text style={[s.btnText, { color: "#F8FAFC" }]}>
                      SHARE / COPY ADDRESS
                    </Text>
                  </Pressable>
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
                <Text style={s.h2}>SPY / TRACK WALLET</Text>
                <Text style={s.muted}>
                  Trace a public Solana wallet: balance, token holdings, recent
                  transactions and linked market references. Never enter a seed
                  phrase or private key.
                </Text>
                <TextInput
                  value={walletAddress}
                  onChangeText={setWalletAddress}
                  autoCapitalize="none"
                  placeholder="Enter public wallet address…"
                  placeholderTextColor="#64748B"
                  style={s.input}
                />
                <Pressable
                  style={[s.button, walletBusy && { opacity: 0.55 }]}
                  disabled={walletBusy}
                  onPress={analyzeWallet}
                >
                  <Text style={s.btnText}>
                    {walletBusy ? "SEARCHING WALLET…" : "SEARCH WALLET"}
                  </Text>
                </Pressable>
                <Text style={s.scanStatus}>
                  {walletStatus || "WALLET CRAWLER · READY FOR PUBLIC ADDRESS"}
                </Text>
                <SpiderRadar
                  mode="wallet"
                  status={walletStatus}
                  busy={walletBusy}
                  records={
                    walletData
                      ? [
                          ...(walletData.tokenHoldings || []),
                          ...(walletData.recentTransactions || []),
                        ]
                      : []
                  }
                />
                {walletData && (
                  <>
                    <View style={s.walletStats}>
                      <View style={s.walletStat}>
                        <Text style={s.walletStatValue}>
                          {Number(walletData.solBalance).toFixed(4)}
                        </Text>
                        <Text style={s.mutedSmall}>SOL balance</Text>
                      </View>
                      <View style={s.walletStat}>
                        <Text style={s.walletStatValue}>
                          {walletData.tokenCount}
                        </Text>
                        <Text style={s.mutedSmall}>Token holdings</Text>
                      </View>
                      <View style={s.walletStat}>
                        <Text style={s.walletStatValue}>
                          {"$" +
                            Number(
                              walletData.tokenPortfolioValueUsd || 0,
                            ).toFixed(0)}
                        </Text>
                        <Text style={s.mutedSmall}>Token value</Text>
                      </View>
                    </View>
                    <Text style={s.section}>TOKEN HOLDINGS</Text>
                    {(walletData.tokenHoldings || []).slice(0, 12).map((t) => (
                      <View key={t.mint} style={s.row}>
                        {t.logo ? (
                          <Image
                            source={{ uri: t.logo }}
                            style={{
                              width: 28,
                              height: 28,
                              borderRadius: 14,
                              marginRight: 8,
                            }}
                          />
                        ) : null}
                        <Text style={s.feature}>
                          {t.symbol ||
                            t.mint.slice(0, 6) + "…" + t.mint.slice(-4)}
                        </Text>
                        <Text style={s.status}>
                          {t.estimatedValueUsd != null
                            ? formatUsd(t.estimatedValueUsd)
                            : Number(t.amount).toLocaleString()}
                        </Text>
                      </View>
                    ))}
                    <Text style={s.section}>RECENT TRANSACTIONS</Text>
                    {(walletData.recentTransactions || [])
                      .slice(0, 8)
                      .map((t) => (
                        <View key={t.signature} style={s.row}>
                          <Text style={s.feature}>
                            {String(t.signature || "").slice(0, 8)}…
                            {String(t.signature || "").slice(-6)}
                          </Text>
                          <Text
                            style={[
                              s.status,
                              { color: t.success ? "#00F5A0" : "#FF3B6B" },
                            ]}
                          >
                            {t.success ? "CONFIRMED" : "FAILED"}
                          </Text>
                        </View>
                      ))}
                    <Text style={s.mutedSmall}>{walletData.notice}</Text>
                  </>
                )}
              </View>
              <View style={s.hero}>
                <Text style={s.h2}>Portfolio Intelligence</Text>
                <Text style={s.muted}>
                  Track your token quantities and estimated value using
                  available live DEX prices. Holdings are stored locally on this
                  device; this is not connected to an exchange or wallet.
                </Text>
                <Text style={s.section}>ESTIMATED PORTFOLIO VALUE</Text>
                <Text
                  style={{ color: "#F8FAFC", fontSize: 28, fontWeight: "900" }}
                >
                  {"$" +
                    portfolioValue.toLocaleString(undefined, {
                      maximumFractionDigits: 2,
                    })}
                </Text>
                <TextInput
                  value={portfolioSymbol}
                  onChangeText={setPortfolioSymbol}
                  autoCapitalize="none"
                  placeholder="Token name, ticker or contract address"
                  placeholderTextColor="#64748B"
                  style={s.input}
                />
                <TextInput
                  value={portfolioAmount}
                  onChangeText={setPortfolioAmount}
                  keyboardType="decimal-pad"
                  placeholder="Quantity held"
                  placeholderTextColor="#64748B"
                  style={s.input}
                />
                <Pressable
                  style={[s.button, portfolioBusy && { opacity: 0.55 }]}
                  disabled={portfolioBusy}
                  onPress={addPortfolioAsset}
                >
                  <Text style={s.btnText}>
                    {portfolioBusy ? "WORKING…" : "ADD HOLDING"}
                  </Text>
                </Pressable>
                <Pressable
                  style={[
                    s.button,
                    { backgroundColor: "#15354b", marginTop: 10 },
                  ]}
                  disabled={portfolioBusy || !portfolio.length}
                  onPress={refreshPortfolio}
                >
                  <Text style={[s.btnText, { color: "#bcefff" }]}>
                    REFRESH MARKET PRICES
                  </Text>
                </Pressable>
                <Text style={s.scanStatus}>{portfolioStatus}</Text>
                {portfolio.map((item) => (
                  <View key={item.key} style={s.tokenRow}>
                    {item.logo ? (
                      <Image
                        source={{ uri: item.logo }}
                        style={{ width: 34, height: 34, borderRadius: 17 }}
                      />
                    ) : (
                      <View style={s.tokenLogo}>
                        <Text style={s.check}>✦</Text>
                      </View>
                    )}
                    <View style={{ flex: 1 }}>
                      <Text style={s.feature}>{item.symbol}</Text>
                      <Text style={s.mutedSmall}>
                        {item.chainId} · {Number(item.amount).toLocaleString()}{" "}
                        units
                      </Text>
                    </View>
                    <View style={{ alignItems: "flex-end" }}>
                      <Text style={s.status}>
                        {"$" +
                          (
                            Number(item.amount) * Number(item.priceUsd)
                          ).toLocaleString(undefined, {
                            maximumFractionDigits: 2,
                          })}
                      </Text>
                      <Pressable
                        onPress={() =>
                          savePortfolio(
                            portfolio.filter((x) => x.key !== item.key),
                          )
                        }
                      >
                        <Text
                          style={{
                            color: "#ff7890",
                            fontSize: 10,
                            marginTop: 5,
                          }}
                        >
                          REMOVE
                        </Text>
                      </Pressable>
                    </View>
                  </View>
                ))}
                {!portfolio.length && (
                  <Text style={s.mutedSmall}>
                    No holdings yet. Add a token to start tracking it.
                  </Text>
                )}
                <Text style={s.mutedSmall}>
                  Values are estimates from indexed DEX prices and may be stale,
                  incomplete or unavailable. No cost basis or profit/loss
                  history is calculated yet.
                </Text>
              </View>
            </>
          )}
          {activeTab === "twitter" && (
            <>
              <View style={s.hero}>
                <Text style={s.h2}>X / TWITTER SEARCHER</Text>
                <Text style={s.muted}>
                  Search public X posts and trace authors, timestamps,
                  engagement and token references. The crawler uses the
                  connected public X API feed when configured.
                </Text>
                <TextInput
                  value={xQuery}
                  onChangeText={setXQuery}
                  placeholder="Search ticker, wallet, project or phrase…"
                  placeholderTextColor="#64748B"
                  style={s.input}
                />
                <Pressable
                  style={[s.button, xBusy && { opacity: 0.55 }]}
                  disabled={xBusy}
                  onPress={searchX}
                >
                  <Text style={s.btnText}>
                    {xBusy ? "SEARCHING X…" : "SEARCH X"}
                  </Text>
                </Pressable>
                <Text style={s.scanStatus}>
                  {xStatus || "X CRAWLER · READY FOR A SEARCH"}
                </Text>
                <SpiderRadar
                  mode="twitter"
                  records={xPosts}
                  status={xStatus}
                  busy={xBusy}
                />
                {xPosts.map((post) => (
                  <Pressable
                    key={post.id}
                    style={{
                      paddingVertical: 11,
                      borderBottomWidth: 1,
                      borderBottomColor: "#1F1F2E",
                    }}
                    onPress={() => post.url && Linking.openURL(post.url)}
                  >
                    <Text style={s.muted}>{post.text}</Text>
                    <Text style={s.mutedSmall}>
                      {post.createdAt || ""} · ♥ {post.metrics?.likes || 0} · ↻{" "}
                      {post.metrics?.reposts || 0}
                    </Text>
                  </Pressable>
                ))}
                <Text style={s.mutedSmall}>
                  If the official X API is not configured, results remain
                  unavailable; no fake posts are generated.
                </Text>
              </View>
            </>
          )}
          {activeTab === "global" && (
            <>
              <View style={s.hero}>
                <Text style={s.h2}>GLOBAL SEARCH</Text>
                <Text style={s.muted}>
                  One search across live token markets, public X posts and
                  public Solana wallet data. Paste a public wallet address to
                  inspect it directly.
                </Text>
                <View style={s.searchRow}>
                  <TextInput
                    value={globalQuery}
                    onChangeText={setGlobalQuery}
                    placeholder="Search tokens, wallets, posts…"
                    placeholderTextColor="#64748B"
                    style={[s.input, { flex: 1, marginBottom: 0 }]}
                  />
                  <Pressable
                    style={[s.scanButton, globalBusy && { opacity: 0.55 }]}
                    disabled={globalBusy}
                    onPress={searchGlobal}
                  >
                    <Text style={s.btnText}>{globalBusy ? "…" : "SEARCH"}</Text>
                  </Pressable>
                </View>
                <Text style={s.scanStatus}>
                  {globalStatus || "GLOBAL CRAWLER · READY"}
                </Text>
                <SpiderRadar
                  mode="global"
                  records={globalResults}
                  status={globalStatus}
                  busy={globalBusy}
                />
                {globalResults.map((item, i) => (
                  <View
                    key={String(
                      item.id || item.address || item.tokenAddress || i,
                    )}
                    style={s.row}
                  >
                    <View style={{ flex: 1 }}>
                      <Text style={s.feature}>
                        {item.type ||
                          item.symbol ||
                          item.name ||
                          "SEARCH RESULT"}
                      </Text>
                      <Text numberOfLines={3} style={s.mutedSmall}>
                        {item.text ||
                          item.address ||
                          item.tokenAddress ||
                          item.name ||
                          item.source}
                      </Text>
                    </View>
                    <Text style={s.status}>{item.source || ""}</Text>
                  </View>
                ))}
                {!globalResults.length && !globalBusy && (
                  <Text style={s.mutedSmall}>
                    Search to trace matching public records. No sample results
                    are shown.
                  </Text>
                )}
              </View>
            </>
          )}
          {activeTab === "signals" && (
            <View style={s.hero}>
              <Text style={s.h2}>Trading Signals</Text>
              <Text style={s.muted}>
                Live technical setups from public DEX market data and real
                GeckoTerminal candles. The engine checks SMA 9/21 crossovers on
                completed public candles. Choose a timeframe; live scans refresh
                every five minutes while this screen is open. It does not
                predict returns.
              </Text>
              <View
                style={[s.statusPanel, !paid && { borderColor: "#F59E0B" }]}
              >
                <Text style={s.statusEyebrow}>SIGNAL ENGINE</Text>
                <Text style={[s.statusTitle, !paid && { color: "#F59E0B" }]}>
                  {paid ? "LIVE SCAN AVAILABLE" : "PREMIUM LOCKED"}
                </Text>
                <Text style={s.mutedSmall}>
                  {paid
                    ? "Only confirmed technical crossovers are listed. No setup is also a valid result."
                    : "Signals unlock after verified premium subscription. The 10-day trial covers research features only."}
                </Text>
              </View>
              <View
                style={{
                  flexDirection: "row",
                  flexWrap: "wrap",
                  gap: 7,
                  marginVertical: 10,
                }}
              >
                {["15m", "1h", "4h", "1d"].map((tf) => (
                  <Pressable
                    key={tf}
                    onPress={() => setSignalTimeframe(tf)}
                    style={{
                      paddingVertical: 8,
                      paddingHorizontal: 13,
                      borderRadius: 9,
                      borderWidth: 1,
                      borderColor:
                        signalTimeframe === tf ? "#7C3AED" : "#1F1F2E",
                      backgroundColor:
                        signalTimeframe === tf ? "#7C3AED" : "#141420",
                    }}
                  >
                    <Text
                      style={{
                        color: signalTimeframe === tf ? "#F8FAFC" : "#00D9F5",
                        fontSize: 11,
                        fontWeight: "900",
                      }}
                    >
                      {tf.toUpperCase()}
                    </Text>
                  </Pressable>
                ))}
              </View>
              <Pressable
                disabled={!paid || signalBusy}
                onPress={refreshLiveSignals}
                style={[s.button, (!paid || signalBusy) && { opacity: 0.5 }]}
              >
                <Text style={s.btnText}>
                  {signalBusy ? "SCANNING…" : "SCAN LIVE TECHNICAL SETUPS"}
                </Text>
              </Pressable>
              <Text style={s.scanStatus}>{signalStatus}</Text>
              {liveSignals.map((item) => (
                <View
                  key={item.id}
                  style={{
                    paddingVertical: 11,
                    borderBottomWidth: 1,
                    borderBottomColor: "#1F1F2E",
                  }}
                >
                  <View style={s.row}>
                    {item.logo ? (
                      <Image
                        source={{ uri: item.logo }}
                        style={{
                          width: 34,
                          height: 34,
                          borderRadius: 17,
                          marginRight: 9,
                        }}
                      />
                    ) : null}
                    <View style={{ flex: 1 }}>
                      <Text style={s.feature}>
                        {item.symbol} ·{" "}
                        {item.setup === "LONG_SETUP"
                          ? "LONG SETUP"
                          : "EXIT SETUP"}
                      </Text>
                      <Text style={s.mutedSmall}>
                        {item.chainId} · {item.timeframe} · {item.strategy}
                      </Text>
                      <Text style={s.mutedSmall}>
                        Liquidity $
                        {Number(item.liquidityUsd || 0).toLocaleString()} · 24h
                        volume ${Number(item.volume24h || 0).toLocaleString()}
                      </Text>
                      {item.riskFlags?.map((flag) => (
                        <Text
                          key={flag}
                          style={{ color: "#ffb36b", fontSize: 9 }}
                        >
                          ⚠ {flag}
                        </Text>
                      ))}
                    </View>
                  </View>
                  {String(item.chainId).toLowerCase() === "solana" &&
                  item.tokenAddress ? (
                    <Pressable
                      onPress={() => {
                        setTradeTokenMint(item.tokenAddress);
                        setActiveTab("auto");
                        setTradeOrderStatus(
                          "Signal token loaded. Choose your amount, then approve the swap in Phantom.",
                        );
                      }}
                      style={{
                        alignSelf: "flex-start",
                        marginTop: 8,
                        paddingVertical: 8,
                        paddingHorizontal: 12,
                        borderRadius: 8,
                        backgroundColor: "#0a3349",
                        borderWidth: 1,
                        borderColor: "#6d54c7",
                      }}
                    >
                      <Text
                        style={{
                          color: "#00D9F5",
                          fontSize: 10,
                          fontWeight: "900",
                        }}
                      >
                        LOAD TOKEN IN AUTO TRADER ›
                      </Text>
                    </Pressable>
                  ) : (
                    <Text style={s.mutedSmall}>
                      Wallet swaps currently support Solana tokens only.
                    </Text>
                  )}
                </View>
              ))}
              {paid && !signalBusy && !liveSignals.length && (
                <Text style={s.mutedSmall}>
                  No confirmed crossover setups returned by the latest scan. No
                  sample signals are inserted.
                </Text>
              )}
              <Text style={s.section}>SIGNAL HISTORY</Text>
              <Text style={s.scanStatus}>{signalHistoryStatus}</Text>
              {signalHistory.map((item) => (
                <View key={String(item.signal_id || item.id)} style={s.row}>
                  {item.logo ? (
                    <Image
                      source={{ uri: item.logo }}
                      style={{
                        width: 32,
                        height: 32,
                        borderRadius: 16,
                        marginRight: 9,
                      }}
                    />
                  ) : null}
                  <View style={{ flex: 1 }}>
                    <Text style={s.feature}>
                      {item.symbol || "Unknown"} ·{" "}
                      {item.setup === "LONG_SETUP" ? "LONG" : "EXIT"}
                    </Text>
                    <Text style={s.mutedSmall}>
                      {item.chain_id} · {item.timeframe} ·{" "}
                      {item.strategy || "SMA 9/21"}
                    </Text>
                    <Text style={s.mutedSmall}>
                      Reference{" "}
                      {item.reference_price
                        ? "$" + Number(item.reference_price).toPrecision(7)
                        : "—"}{" "}
                      · Current{" "}
                      {item.current_price
                        ? "$" + Number(item.current_price).toPrecision(7)
                        : "—"}
                    </Text>
                    <Text style={s.mutedSmall}>
                      {item.detected_at ||
                        item.created_at ||
                        "Time unavailable"}{" "}
                      ·{" "}
                      {item.return_percent == null
                        ? "No live return yet"
                        : (Number(item.return_percent) >= 0 ? "+" : "") +
                          Number(item.return_percent).toFixed(2) +
                          "% since signal"}
                    </Text>
                  </View>
                  <Text
                    style={[
                      s.status,
                      {
                        color:
                          item.return_percent == null
                            ? "#00D9F5"
                            : Number(item.return_percent) >= 0
                              ? "#00F5A0"
                              : "#FF3B6B",
                      },
                    ]}
                  >
                    {item.outcome_status || "TRACKING"}
                  </Text>
                </View>
              ))}
              {!signalHistory.length && (
                <Text style={s.mutedSmall}>
                  No saved signals yet. Each successful scan adds its actual
                  detections. A signal is not an executed trade.
                </Text>
              )}
              <Text style={s.mutedSmall}>
                Signals are technical observations, not financial advice or
                guaranteed outcomes. Public DEX data can be delayed or
                manipulated. EXIT SETUP is not a short-sale instruction. Signals
                are not automatically traded. Every swap still requires approval
                in the connected wallet.
              </Text>
            </View>
          )}
          {activeTab === "assistant" && (
            <View style={s.hero}>
              <Text style={s.h2}>HUNTX AI · JARVIS / ULTRON</Text>
              <Text style={s.muted}>
                A separate research assistant for HUNTX, market concepts, app
                help and risk controls. It cannot sign transactions or control
                your wallets.
              </Text>
              <View
                style={{
                  alignItems: "center",
                  justifyContent: "center",
                  paddingVertical: 20,
                }}
              >
                {assistantAvatarMode === "orb" ? (
                  <View
                    style={{
                      width: 116,
                      height: 116,
                      borderRadius: 58,
                      alignItems: "center",
                      justifyContent: "center",
                      backgroundColor: "#141420",
                      borderWidth: 2,
                      borderColor: "#7C3AED",
                      shadowColor: "#7C3AED",
                      shadowOpacity: 0.9,
                      shadowRadius: 24,
                      elevation: 12,
                    }}
                  >
                    <View
                      style={{
                        width: 78,
                        height: 78,
                        borderRadius: 39,
                        backgroundColor: "#141420",
                        borderWidth: 2,
                        borderColor: "#00D9F5",
                        alignItems: "center",
                        justifyContent: "center",
                      }}
                    >
                      <View
                        style={{
                          width: 38,
                          height: 38,
                          borderRadius: 19,
                          backgroundColor: "#00D9F5",
                          opacity: 0.9,
                        }}
                      />
                    </View>
                  </View>
                ) : (
                  <View
                    style={{
                      width: 116,
                      height: 116,
                      borderRadius: 58,
                      alignItems: "center",
                      justifyContent: "center",
                      backgroundColor: "#141420",
                      borderWidth: 2,
                      borderColor: "#00D9F5",
                      shadowColor: "#00D9F5",
                      shadowOpacity: 0.7,
                      shadowRadius: 18,
                      elevation: 10,
                    }}
                  >
                    <View
                      style={{
                        flexDirection: "row",
                        gap: 20,
                        marginBottom: 13,
                      }}
                    >
                      <View
                        style={{
                          width: 9,
                          height: 9,
                          borderRadius: 5,
                          backgroundColor: "#00D9F5",
                        }}
                      />
                      <View
                        style={{
                          width: 9,
                          height: 9,
                          borderRadius: 5,
                          backgroundColor: "#00D9F5",
                        }}
                      />
                    </View>
                    <View
                      style={{
                        width: 32,
                        height: 3,
                        borderRadius: 2,
                        backgroundColor: "#7C3AED",
                      }}
                    />
                    <Text
                      style={{
                        color: "#00D9F5",
                        fontSize: 9,
                        fontWeight: "900",
                        letterSpacing: 2,
                        marginTop: 8,
                      }}
                    >
                      HUNTX
                    </Text>
                  </View>
                )}
                <Text
                  style={{
                    color: "#00D9F5",
                    fontSize: 10,
                    fontWeight: "900",
                    letterSpacing: 2,
                    marginTop: 12,
                  }}
                >
                  {assistantPersona === "command"
                    ? "JARVIS"
                    : assistantPersona === "sentinel"
                      ? "ULTRON"
                      : "ANALYST"}{" "}
                  · {assistantStatus}
                </Text>
              </View>
              <View
                style={{
                  flexDirection: "row",
                  gap: 6,
                  flexWrap: "wrap",
                  marginBottom: 10,
                }}
              >
                {[
                  { id: "command", label: "JARVIS" },
                  { id: "sentinel", label: "ULTRON" },
                  { id: "analyst", label: "ANALYST" },
                ].map((p) => (
                  <Pressable
                    key={p.id}
                    onPress={() => setAssistantPersona(p.id)}
                    style={{
                      paddingVertical: 8,
                      paddingHorizontal: 12,
                      borderRadius: 9,
                      borderWidth: 1,
                      borderColor:
                        assistantPersona === p.id ? "#7C3AED" : "#1F1F2E",
                      backgroundColor:
                        assistantPersona === p.id ? "#7C3AED" : "#141420",
                    }}
                  >
                    <Text
                      style={{
                        color: "#F8FAFC",
                        fontSize: 10,
                        fontWeight: "900",
                      }}
                    >
                      {p.label}
                    </Text>
                  </Pressable>
                ))}
              </View>
              <View style={{ flexDirection: "row", gap: 8, marginBottom: 10 }}>
                <Pressable
                  onPress={() => setAssistantAvatarMode("orb")}
                  style={{
                    flex: 1,
                    padding: 9,
                    borderRadius: 8,
                    backgroundColor:
                      assistantAvatarMode === "orb" ? "#7C3AED" : "#141420",
                    borderWidth: 1,
                    borderColor: "#1F1F2E",
                  }}
                >
                  <Text
                    style={{
                      color: "#cdefff",
                      fontSize: 10,
                      textAlign: "center",
                      fontWeight: "900",
                    }}
                  >
                    ENERGY ORB
                  </Text>
                </Pressable>
                <Pressable
                  onPress={() => setAssistantAvatarMode("face")}
                  style={{
                    flex: 1,
                    padding: 9,
                    borderRadius: 8,
                    backgroundColor:
                      assistantAvatarMode === "face" ? "#7C3AED" : "#141420",
                    borderWidth: 1,
                    borderColor: "#1F1F2E",
                  }}
                >
                  <Text
                    style={{
                      color: "#cdefff",
                      fontSize: 10,
                      textAlign: "center",
                      fontWeight: "900",
                    }}
                  >
                    AI FACE
                  </Text>
                </Pressable>
              </View>
              <View
                style={{
                  flexDirection: "row",
                  justifyContent: "space-between",
                  alignItems: "center",
                  marginVertical: 8,
                }}
              >
                <Text style={s.section}>CONVERSATION</Text>
                <View style={{ flexDirection: "row", gap: 12 }}>
                  <Pressable
                    onPress={() => setAssistantVoiceEnabled((v) => !v)}
                  >
                    <Text
                      style={{
                        color: "#00D9F5",
                        fontSize: 10,
                        fontWeight: "900",
                      }}
                    >
                      {assistantVoiceEnabled ? "VOICE ON" : "VOICE OFF"}
                    </Text>
                  </Pressable>
                  <Pressable onPress={() => Speech.stop()}>
                    <Text
                      style={{
                        color: "#ffb4cf",
                        fontSize: 10,
                        fontWeight: "900",
                      }}
                    >
                      STOP VOICE
                    </Text>
                  </Pressable>
                  <Pressable onPress={clearAssistantHistory}>
                    <Text
                      style={{
                        color: "#ffb4cf",
                        fontSize: 10,
                        fontWeight: "900",
                      }}
                    >
                      CLEAR
                    </Text>
                  </Pressable>
                </View>
              </View>
              <View
                style={{
                  minHeight: 180,
                  maxHeight: 390,
                  backgroundColor: "#080d1a",
                  borderRadius: 12,
                  borderWidth: 1,
                  borderColor: "#1F1F2E",
                  padding: 10,
                }}
              >
                {assistantMessages.map((item, index) => (
                  <View
                    key={String(index)}
                    style={{
                      alignSelf:
                        item.role === "user" ? "flex-end" : "flex-start",
                      maxWidth: "92%",
                      backgroundColor:
                        item.role === "user" ? "#2a2050" : "#10263a",
                      borderRadius: 12,
                      padding: 10,
                      marginVertical: 5,
                      borderWidth: 1,
                      borderColor: item.role === "user" ? "#7559bd" : "#28506a",
                    }}
                  >
                    <Text
                      style={{ color: "#e5f6ff", fontSize: 12, lineHeight: 18 }}
                    >
                      {item.content}
                    </Text>
                    {item.role === "assistant" &&
                      extractSolanaMints(item.content).map((mint) => {
                        const info = assistantTokens[mint];
                        const token = info?.token || null;
                        const quickBuyBlocker =
                          !authToken || !paid
                            ? "PREMIUM SIGN-IN REQUIRED"
                            : !phantomSdkReady
                              ? "PHANTOM SDK KEY NEEDED"
                              : !isLoggedIn || !walletAddress
                                ? "CONNECT PHANTOM WALLET"
                                : !(Number(tradeAmountUsd) > 0) ||
                                    !Number.isFinite(Number(tradeAmountUsd))
                                  ? "SET A BUY AMOUNT IN AUTO"
                                  : Number(tradeAmountUsd) > maxTradeUsd
                                    ? "ABOVE YOUR PER-TRADE LIMIT"
                                    : tradeOrderBusy
                                      ? "ORDER IN PROGRESS"
                                      : !info
                                        ? "CHECKING LIVE MARKET"
                                        : !token
                                          ? "TOKEN NOT VERIFIED IN LIVE MARKET INDEX"
                                          : "";
                        const canQuickBuy = !quickBuyBlocker;
                        return (
                          <View
                            key={mint}
                            style={{
                              marginTop: 9,
                              padding: 10,
                              borderRadius: 10,
                              borderWidth: 1,
                              borderColor: "#1F1F2E",
                              backgroundColor: "#0E0E16",
                            }}
                          >
                            <Text
                              style={{
                                color: "#F8FAFC",
                                fontSize: 12,
                                fontWeight: "900",
                              }}
                            >
                              {token
                                ? token.symbol || token.name || "TOKEN"
                                : info
                                  ? info.status === "NOT_INDEXED"
                                    ? "TOKEN NOT INDEXED"
                                    : "MARKET LOOKUP UNAVAILABLE"
                                  : "CHECKING LIVE MARKET…"}
                            </Text>
                            <Text
                              selectable
                              style={{
                                color: "#64748B",
                                fontSize: 9,
                                marginTop: 2,
                              }}
                            >
                              {mint}
                            </Text>
                            {token ? (
                              <Text
                                style={{
                                  color: "#00D9F5",
                                  fontSize: 10,
                                  marginTop: 4,
                                }}
                              >
                                {token.name || "Token"} · Price{" "}
                                {token.priceUsd
                                  ? "$" + Number(token.priceUsd).toPrecision(7)
                                  : "not indexed"}{" "}
                                · Liq{" "}
                                {token.liquidityUsd
                                  ? "$" +
                                    Number(token.liquidityUsd).toLocaleString()
                                  : "—"}
                              </Text>
                            ) : null}
                            {token && canQuickBuy ? (
                              <Pressable
                                accessibilityRole="button"
                                accessibilityLabel={
                                  "Quick buy " +
                                  String(token.symbol || "token") +
                                  " with Phantom approval"
                                }
                                onPress={() =>
                                  executeWalletOrder("BUY", { tokenMint: mint })
                                }
                                style={{
                                  minHeight: 36,
                                  marginTop: 8,
                                  borderRadius: 10,
                                  backgroundColor: "#7C3AED",
                                  alignItems: "center",
                                  justifyContent: "center",
                                  paddingHorizontal: 10,
                                }}
                              >
                                <Text
                                  style={{
                                    color: "#F8FAFC",
                                    fontSize: 10,
                                    fontWeight: "900",
                                  }}
                                >
                                  QUICK BUY ·{" "}
                                  {formatUsd(Number(tradeAmountUsd))} · PHANTOM
                                  APPROVAL
                                </Text>
                              </Pressable>
                            ) : (
                              <Text
                                style={{
                                  color: "#F59E0B",
                                  fontSize: 9,
                                  fontWeight: "800",
                                  marginTop: 6,
                                }}
                              >
                                QUICK BUY UNAVAILABLE ·{" "}
                                {quickBuyBlocker || "NOT ELIGIBLE"}
                              </Text>
                            )}
                            <Text
                              style={{
                                color: "#F59E0B",
                                fontSize: 8,
                                fontWeight: "800",
                                marginTop: 4,
                              }}
                            >
                              1% HUNTX PLATFORM FEE APPLIES TO THE CONFIRMED BUY
                              · DISCLOSED BEFORE PHANTOM APPROVAL · NEVER
                              CHARGED ON FAILED OR CANCELLED TRADES
                            </Text>
                            {authToken && paid ? (
                              <Text
                                style={{
                                  color: "#64748B",
                                  fontSize: 9,
                                  marginTop: 4,
                                }}
                              >
                                {tradeOrderBusy
                                  ? "Checking limits and preparing the order…"
                                  : tradeOrderStatus}
                              </Text>
                            ) : null}
                            <Text
                              style={{
                                color: "#64748B",
                                fontSize: 8,
                                marginTop: 4,
                              }}
                            >
                              Market data comes from the live crawler search.
                              Quick buy only prepares a Jupiter order for your
                              approval in Phantom. Server risk limits still
                              apply.
                            </Text>
                          </View>
                        );
                      })}
                  </View>
                ))}
                {!assistantMessages.length && (
                  <Text style={[s.mutedSmall, { lineHeight: 18 }]}>
                    Welcome to HUNTX Command. Ask about market research, Solana,
                    risk controls or how to use the app. Use your keyboard
                    microphone for voice dictation; I can speak responses aloud.
                  </Text>
                )}
                {assistantBusy && (
                  <Text style={s.scanStatus}>HUNTX AI IS THINKING…</Text>
                )}
              </View>
              <TextInput
                value={assistantInput}
                onChangeText={setAssistantInput}
                multiline
                placeholder="Message your HUNTX assistant…"
                placeholderTextColor="#64748B"
                style={[s.input, { minHeight: 72, textAlignVertical: "top" }]}
                editable={!assistantBusy}
              />
              <Pressable
                style={[
                  s.button,
                  {
                    marginTop: 4,
                    opacity:
                      assistantBusy || !assistantInput.trim() || !paid
                        ? 0.45
                        : 1,
                  },
                ]}
                disabled={assistantBusy || !assistantInput.trim() || !paid}
                onPress={sendAssistantMessage}
              >
                <Text style={s.btnText}>
                  {assistantBusy ? "PROCESSING…" : "SEND MESSAGE"}
                </Text>
              </Pressable>
              {!paid && (
                <Text style={s.scanStatus}>
                  PREMIUM FEATURE · SIGN IN AND ACTIVATE A SUBSCRIPTION TO CHAT.
                </Text>
              )}
              <Text style={s.mutedSmall}>
                Voice output uses the device's installed speech engine. Voice
                input uses the keyboard's dictation feature in this build. The
                assistant does not place trades or access private wallet
                credentials.
              </Text>
            </View>
          )}
          {activeTab === "auto" && (
            <View style={s.hero}>
              <Text style={s.h2}>Automatic Trading</Text>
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
              </View>
              <View
                style={[
                  s.statusPanel,
                  {
                    marginBottom: 14,
                    borderColor: "#7C3AED",
                    backgroundColor: "#0E0E16",
                  },
                ]}
              >
                <Text style={s.statusEyebrow}>
                  SPIDER WALLET · DEDICATED AUTO-TRADING WALLET
                </Text>
                <Text style={s.statusTitle}>
                  {spiderWallet
                    ? spiderAutomation
                      ? "AUTONOMOUS MODE ENABLED"
                      : "SPIDER WALLET READY"
                    : "NO SPIDER WALLET CREATED"}
                </Text>
                <Text style={s.mutedSmall}>
                  A separate managed Solana wallet for automation. It is not
                  your Phantom wallet. Only deposit funds you deliberately
                  allocate to it. The signing provider manages key material;
                  HUNTX never requests your Phantom recovery phrase.
                </Text>
                {spiderWallet ? (
                  <>
                    <Text selectable style={[s.feature, { marginTop: 9 }]}>
                      {spiderWallet.address}
                    </Text>
                    <Text style={s.scanStatus}>
                      AVAILABLE SOL ·{" "}
                      {spiderWallet.balance_sol == null
                        ? "BALANCE UNAVAILABLE"
                        : Number(spiderWallet.balance_sol).toFixed(5) + " SOL"}
                    </Text>
                    {spiderRecentWithdrawals.length > 0 && (
                      <View
                        style={{
                          marginTop: 8,
                          padding: 9,
                          borderRadius: 8,
                          backgroundColor: "#141420",
                        }}
                      >
                        <Text style={s.statusEyebrow}>RECENT WITHDRAWALS</Text>
                        {spiderRecentWithdrawals.slice(0, 3).map((w, index) => (
                          <Text key={String(index)} style={s.mutedSmall}>
                            {w.status} · {Number(w.amount_sol || 0).toFixed(5)}{" "}
                            SOL{" "}
                            {w.signature
                              ? "· " + w.signature.slice(0, 12) + "…"
                              : ""}
                          </Text>
                        ))}
                      </View>
                    )}
                    <TextInput
                      value={withdrawRecipient}
                      onChangeText={setWithdrawRecipient}
                      placeholder="Destination Solana wallet address"
                      placeholderTextColor="#64748B"
                      autoCapitalize="none"
                      style={s.input}
                    />
                    <TextInput
                      value={withdrawAmount}
                      onChangeText={setWithdrawAmount}
                      placeholder="Amount to withdraw (SOL)"
                      placeholderTextColor="#64748B"
                      keyboardType="decimal-pad"
                      style={s.input}
                    />
                    <Pressable
                      style={[
                        s.button,
                        {
                          marginTop: 2,
                          backgroundColor: "#141420",
                          borderColor: "#00D9F5",
                          borderWidth: 1,
                          opacity: withdrawBusy ? 0.5 : 1,
                        },
                      ]}
                      disabled={withdrawBusy || !authToken}
                      onPress={submitSpiderWithdrawal}
                    >
                      <Text style={[s.btnText, { color: "#F8FAFC" }]}>
                        {withdrawBusy
                          ? "WITHDRAWING…"
                          : "WITHDRAW SOL TO EXTERNAL WALLET"}
                      </Text>
                    </Pressable>
                    <View
                      style={{
                        flexDirection: "row",
                        flexWrap: "wrap",
                        gap: 6,
                        marginTop: 10,
                      }}
                    >
                      {["15m", "1h", "4h", "1d"].map((tf) => (
                        <Pressable
                          key={tf}
                          onPress={() => setSpiderTimeframe(tf)}
                          style={{
                            paddingVertical: 7,
                            paddingHorizontal: 11,
                            borderRadius: 8,
                            borderWidth: 1,
                            borderColor:
                              spiderTimeframe === tf ? "#7C3AED" : "#1F1F2E",
                            backgroundColor:
                              spiderTimeframe === tf ? "#7C3AED" : "#141420",
                          }}
                        >
                          <Text
                            style={{
                              color: "#F8FAFC",
                              fontSize: 10,
                              fontWeight: "900",
                            }}
                          >
                            {tf}
                          </Text>
                        </Pressable>
                      ))}
                    </View>
                    <Pressable
                      style={[
                        s.button,
                        {
                          marginTop: 10,
                          opacity:
                            spiderWalletBusy || spiderAutomation || !paid
                              ? 0.45
                              : 1,
                        },
                      ]}
                      disabled={spiderWalletBusy || spiderAutomation || !paid}
                      onPress={() => configureSpiderAutomation(true)}
                    >
                      <Text style={s.btnText}>
                        {spiderWalletBusy
                          ? "PLEASE WAIT"
                          : spiderAutomation
                            ? "AUTONOMOUS MODE ENABLED"
                            : "ENABLE SPIDER AUTO TRADING"}
                      </Text>
                    </Pressable>
                    <Pressable
                      style={[
                        s.button,
                        {
                          marginTop: 8,
                          backgroundColor: "#141420",
                          borderColor: "#8d466d",
                        },
                      ]}
                      disabled={spiderWalletBusy || !spiderAutomation}
                      onPress={() => configureSpiderAutomation(false)}
                    >
                      <Text style={[s.btnText, { color: "#ffd8e9" }]}>
                        EMERGENCY PAUSE AUTOMATION
                      </Text>
                    </Pressable>
                  </>
                ) : (
                  <>
                    <Pressable
                      onPress={() => setSpiderWalletConsent((v) => !v)}
                      style={{
                        flexDirection: "row",
                        alignItems: "center",
                        marginTop: 12,
                        paddingVertical: 8,
                      }}
                    >
                      <Text
                        style={{
                          color: spiderWalletConsent ? "#00D9F5" : "#64748B",
                          fontSize: 18,
                          marginRight: 9,
                        }}
                      >
                        {spiderWalletConsent ? "☑" : "□"}
                      </Text>
                      <Text style={s.mutedSmall}>
                        I understand this is a separate managed wallet and HUNTX
                        automation may sign trades from it after I explicitly
                        enable automation.
                      </Text>
                    </Pressable>
                    <Pressable
                      style={[
                        s.button,
                        {
                          marginTop: 6,
                          opacity:
                            spiderWalletBusy || !spiderWalletConsent || !paid
                              ? 0.45
                              : 1,
                        },
                      ]}
                      disabled={
                        spiderWalletBusy || !spiderWalletConsent || !paid
                      }
                      onPress={createSpiderWallet}
                    >
                      <Text style={s.btnText}>
                        {spiderWalletBusy
                          ? "CREATING…"
                          : "CREATE SPIDER WALLET"}
                      </Text>
                    </Pressable>
                  </>
                )}
                <Text style={s.scanStatus}>{spiderWalletStatus}</Text>
                <Text style={s.mutedSmall}>
                  Withdrawals remain available after subscription cancellation.
                  Autonomous trading requires premium access, a managed-wallet
                  policy, provider credentials and a running background worker.
                </Text>
              </View>
              <View style={s.statusPanel}>
                <Text style={s.statusEyebrow}>EXECUTION STATUS</Text>
                <Text style={s.statusTitle}>
                  {isLoggedIn && walletAddress
                    ? "WALLET CONNECTED · MANUAL SIGNING"
                    : "NO WALLET CONNECTED"}
                </Text>
                <Text style={s.mutedSmall}>
                  Phantom is for wallet-approved manual swaps. Spider Wallet is
                  a separate managed wallet for optional autonomous trading.
                  Automation stays disabled until provider policies, credentials
                  and the background worker are configured and verified.
                </Text>
              </View>
              <Text style={s.section}>SOLANA WALLET · PHANTOM</Text>
              <View style={s.statusPanel}>
                <Text style={s.statusEyebrow}>SELF-CUSTODY WALLET</Text>
                <Text style={s.statusTitle}>
                  {isLoggedIn && walletAddress
                    ? "WALLET CONNECTED"
                    : "WALLET NOT CONNECTED"}
                </Text>
                <Text style={s.mutedSmall}>
                  {isLoggedIn && walletAddress
                    ? walletAddress
                    : phantomSdkReady
                      ? "Connect your Phantom wallet to approve Solana swaps."
                      : "Wallet provider is integrated, but the Phantom SDK key has not been configured."}
                </Text>
                {!isLoggedIn ? (
                  <Pressable
                    style={[s.button, { marginTop: 12 }]}
                    disabled={!phantomSdkReady}
                    onPress={() => showLoginOptions()}
                  >
                    <Text style={s.btnText}>
                      {phantomSdkReady
                        ? "CONNECT PHANTOM WALLET"
                        : "PHANTOM SETUP REQUIRED"}
                    </Text>
                  </Pressable>
                ) : (
                  <Pressable
                    style={[
                      s.button,
                      { marginTop: 12, backgroundColor: "#152b3e" },
                    ]}
                    onPress={async () => {
                      try {
                        await logout();
                        setWalletAddress("");
                        setTradeOrderStatus("Wallet disconnected.");
                      } catch (e) {
                        setTradeOrderStatus(
                          String(e.message || "Could not disconnect wallet."),
                        );
                      }
                    }}
                  >
                    <Text style={[s.btnText, { color: "#F8FAFC" }]}>
                      DISCONNECT WALLET
                    </Text>
                  </Pressable>
                )}
              </View>
              <Text style={s.section}>WALLET-APPROVED SOLANA SWAP</Text>
              <Text style={s.mutedSmall}>
                Paste a Solana token mint. HUNTX requests a Jupiter route,
                checks your server risk limits for buys, and asks Phantom to
                sign. Sell orders remain available to reduce risk. Unsupported
                pump.fun bonding-curve tokens may not have a Jupiter route yet.
              </Text>
              <TextInput
                value={tradeTokenMint}
                onChangeText={setTradeTokenMint}
                autoCapitalize="none"
                autoCorrect={false}
                placeholder="Solana token mint address"
                placeholderTextColor="#64748B"
                style={s.input}
              />
              <TextInput
                value={tradeAmountUsd}
                onChangeText={setTradeAmountUsd}
                keyboardType="decimal-pad"
                placeholder="BUY amount in USD"
                placeholderTextColor="#64748B"
                style={s.input}
              />
              <Pressable
                disabled={
                  tradeOrderBusy || !isLoggedIn || !paid || !phantomSdkReady
                }
                onPress={() => executeWalletOrder("BUY")}
                style={[
                  s.button,
                  {
                    marginTop: 6,
                    opacity:
                      tradeOrderBusy || !isLoggedIn || !paid || !phantomSdkReady
                        ? 0.45
                        : 1,
                  },
                ]}
              >
                <Text style={s.btnText}>
                  {tradeOrderBusy ? "PROCESSING…" : "BUY WITH PHANTOM · SOL"}
                </Text>
              </Pressable>
              <TextInput
                value={tradeTokenAmount}
                onChangeText={setTradeTokenAmount}
                keyboardType="decimal-pad"
                placeholder="SELL token quantity"
                placeholderTextColor="#64748B"
                style={s.input}
              />
              <Pressable
                disabled={
                  tradeOrderBusy || !isLoggedIn || !paid || !phantomSdkReady
                }
                onPress={() => executeWalletOrder("SELL")}
                style={[
                  s.button,
                  {
                    marginTop: 6,
                    backgroundColor: "#18344a",
                    opacity:
                      tradeOrderBusy || !isLoggedIn || !paid || !phantomSdkReady
                        ? 0.45
                        : 1,
                  },
                ]}
              >
                <Text style={[s.btnText, { color: "#d9f7ff" }]}>
                  {tradeOrderBusy ? "PROCESSING…" : "SELL WITH PHANTOM · SOL"}
                </Text>
              </Pressable>
              {tradeFeePreview ? (
                <View
                  style={[
                    s.statusPanel,
                    { marginTop: 10, borderColor: "#00D9F5" },
                  ]}
                >
                  <Text style={s.statusEyebrow}>
                    NEXT ORDER · 1% PLATFORM FEE DISCLOSURE
                  </Text>
                  <Text style={s.mutedSmall}>
                    {String(tradeFeePreview.side || "")} · 1% ·{" "}
                    {tradeFeePreview.fee_amount != null
                      ? String(Number(tradeFeePreview.fee_amount).toFixed(6)) +
                        " " +
                        String(tradeFeePreview.currency || "")
                      : "CALCULATED ON CONFIRMATION"}
                    {tradeFeePreview.fee_usd != null
                      ? " (" + formatUsd(tradeFeePreview.fee_usd) + ")"
                      : ""}
                  </Text>
                  <Text selectable style={s.mutedSmall}>
                    RECEIVING WALLET ·{" "}
                    {tradeFeePreview.receiving_wallet || "NOT CONFIGURED"}
                  </Text>
                  <Text style={s.mutedSmall}>{tradeFeePreview.notice}</Text>
                </View>
              ) : null}
              {tradeFeeNotice ? (
                <Text style={s.scanStatus}>{tradeFeeNotice}</Text>
              ) : null}
              <Text style={s.scanStatus}>{tradeOrderStatus}</Text>
              <Text style={s.mutedSmall}>
                Each Phantom swap requires your wallet's approval. HUNTX never
                asks for or stores a recovery phrase. Use Spider Wallet above
                for separate autonomous trading after it has been configured and
                explicitly enabled.
              </Text>
              <Text style={s.section}>ETHEREUM / BNB CHAIN · BUYER WALLET</Text>
              <Text style={s.mutedSmall}>
                HUNTX prepares an Ethereum or BNB Chain swap from a live 0x
                quote, checks your server risk limits for buys, and opens a
                secure trade page in your own EVM wallet. Your wallet signs and
                sends every transaction. HUNTX verifies the confirmed receipt
                before recording the trade and calculating the 1% fee. Solana
                Phantom trading stays separate above.
              </Text>
              <View style={{ flexDirection: "row", gap: 8, marginTop: 10 }}>
                {["ethereum", "bsc"].map((chainKey) => (
                  <Pressable
                    key={chainKey}
                    onPress={() => {
                      setEvmChain(chainKey);
                      setEvmTradeStatus(
                        "Selected " +
                          (chainKey === "bsc"
                            ? "BNB Chain (BSC)"
                            : "Ethereum") +
                          ". Prepare the order to see the 1% fee before wallet approval.",
                      );
                    }}
                    style={[
                      s.button,
                      {
                        flex: 1,
                        marginTop: 0,
                        backgroundColor:
                          evmChain === chainKey ? "#16445d" : "#0E0E16",
                        borderWidth: 1,
                        borderColor:
                          evmChain === chainKey ? "#00D9F5" : "#1F1F2E",
                      },
                    ]}
                  >
                    <Text style={s.btnText}>
                      {chainKey === "bsc" ? "BNB CHAIN (BSC)" : "ETHEREUM"}
                    </Text>
                  </Pressable>
                ))}
              </View>
              <Text style={s.scanStatus}>
                {evmStatus[evmChain]
                  ? evmChain.toUpperCase() +
                    " · " +
                    String(evmStatus[evmChain].status || "NOT_CONFIGURED") +
                    (evmStatus[evmChain].configured
                      ? " · 0x router · max slippage " +
                        String(evmStatus[evmChain].max_slippage_bps) +
                        " bps"
                      : " · " +
                        String(
                          evmStatus[evmChain].reason || "configuration missing",
                        ))
                  : "EVM EXECUTION STATUS NOT CHECKED"}
              </Text>
              <Text style={s.mutedSmall}>
                {evmStatus[evmChain]?.wallet_authorization ||
                  "Your own EVM wallet signs and broadcasts every transaction. HUNTX never asks for a private key or seed phrase."}
              </Text>
              <TextInput
                value={evmTokenAddress}
                onChangeText={setEvmTokenAddress}
                autoCapitalize="none"
                autoCorrect={false}
                placeholder="Token contract address (0x…)"
                placeholderTextColor="#64748B"
                style={s.input}
              />
              <TextInput
                value={evmAmountUsd}
                onChangeText={setEvmAmountUsd}
                keyboardType="decimal-pad"
                placeholder="BUY amount in USD"
                placeholderTextColor="#64748B"
                style={s.input}
              />
              <Pressable
                disabled={
                  evmTradeBusy ||
                  TEST_MODE ||
                  !paid ||
                  !authToken ||
                  !evmStatus[evmChain]?.configured
                }
                onPress={() => openEvmTrade("BUY")}
                style={[
                  s.button,
                  {
                    marginTop: 6,
                    opacity:
                      evmTradeBusy ||
                      TEST_MODE ||
                      !paid ||
                      !authToken ||
                      !evmStatus[evmChain]?.configured
                        ? 0.45
                        : 1,
                  },
                ]}
              >
                <Text style={s.btnText}>
                  {evmTradeBusy
                    ? "OPENING WALLET BROWSER…"
                    : "OPEN BUY IN METAMASK · " +
                      (evmChain === "bsc" ? "BSC" : "ETH") +
                      " · 1% FEE SHOWN FIRST"}
                </Text>
              </Pressable>
              <TextInput
                value={evmTokenAmount}
                onChangeText={setEvmTokenAmount}
                keyboardType="decimal-pad"
                placeholder="SELL token quantity"
                placeholderTextColor="#64748B"
                style={s.input}
              />
              <Pressable
                disabled={
                  evmTradeBusy ||
                  TEST_MODE ||
                  !paid ||
                  !authToken ||
                  !evmStatus[evmChain]?.configured
                }
                onPress={() => openEvmTrade("SELL")}
                style={[
                  s.button,
                  {
                    marginTop: 6,
                    backgroundColor: "#18344a",
                    opacity:
                      evmTradeBusy ||
                      TEST_MODE ||
                      !paid ||
                      !authToken ||
                      !evmStatus[evmChain]?.configured
                        ? 0.45
                        : 1,
                  },
                ]}
              >
                <Text style={[s.btnText, { color: "#d9f7ff" }]}>
                  {evmTradeBusy
                    ? "OPENING WALLET BROWSER…"
                    : "OPEN SELL IN METAMASK · " +
                      (evmChain === "bsc" ? "BSC" : "ETH") +
                      " · 1% FEE SHOWN FIRST"}
                </Text>
              </Pressable>
              {evmLastLink ? (
                <Pressable
                  style={[
                    s.button,
                    { marginTop: 6, backgroundColor: "#15243a" },
                  ]}
                  onPress={() => Share.share({ message: evmLastLink })}
                >
                  <Text style={[s.btnText, { color: "#cfe9ff" }]}>
                    SHARE SINGLE-USE TRADE LINK
                  </Text>
                </Pressable>
              ) : null}
              {evmFeeNotice ? (
                <Text style={s.mutedSmall}>{evmFeeNotice}</Text>
              ) : null}
              <Text style={s.scanStatus}>{evmTradeStatus}</Text>
              <Text style={s.mutedSmall}>
                The trade page runs at {"evm-trade.html"} in your wallet
                browser. It shows the 1% fee and receiving wallet before you
                approve the swap, then asks your wallet to send the separate 1%
                fee transfer after confirmation. Failed, reverted or cancelled
                transactions are never charged, and HUNTX never receives your
                private key or seed phrase.
              </Text>
              <Text style={s.section}>PLATFORM TRADING FEE · 1%</Text>
              <View style={s.statusPanel}>
                <Text style={s.statusEyebrow}>
                  MANDATORY 1% ON EVERY CONFIRMED BUY AND SELL
                </Text>
                <Text style={s.mutedSmall}>
                  BUY fee is 1% of the actual confirmed buy amount. SELL fee is
                  1% of the actual confirmed sell proceeds. It applies to manual
                  Phantom trades and Spider Wallet automated trades. Failed,
                  reverted or cancelled transactions are never charged. Network
                  gas and router fees are separate. Spider Wallet payment is
                  automatic from the managed wallet; Phantom asks you to sign
                  the separate 1% fee transfer after confirmation.
                </Text>
                {["solana", "ethereum", "bsc"].map((chainKey) => {
                  const feeChain = feeChains[chainKey];
                  return (
                    <View key={chainKey} style={{ marginTop: 8 }}>
                      <Text style={s.feature}>
                        {chainKey.toUpperCase()} ·{" "}
                        {feeChain ? feeChain.status : "NOT_CHECKED"} ·{" "}
                        {feeChain?.currency || "—"}
                      </Text>
                      <Text selectable style={s.mutedSmall}>
                        {feeChain?.configured
                          ? "RECEIVING WALLET · " +
                            String(feeChain.receiving_wallet || "")
                          : "NOT CONFIGURED · " +
                            String(
                              feeChain?.reason || "fee wallet not supplied",
                            )}
                      </Text>
                    </View>
                  );
                })}
                <Text style={s.scanStatus}>{feeStatusText}</Text>
              </View>
              <Text style={s.section}>YOUR RISK SETTINGS</Text>
              <View style={s.riskGrid}>
                <View style={s.riskCard}>
                  <View
                    style={{
                      flexDirection: "row",
                      justifyContent: "space-between",
                      alignItems: "center",
                    }}
                  >
                    <Text style={s.feature}>MAXIMUM PER TRADE</Text>
                    <Text
                      style={{
                        color: "#00D9F5",
                        fontSize: 18,
                        fontWeight: "900",
                      }}
                    >
                      {formatUsd(maxTradeUsd)}
                    </Text>
                  </View>
                  <Text style={s.mutedSmall}>
                    Choose your own maximum USD amount for each trade. HUNTX
                    enforces the limit you set.
                  </Text>
                  <TextInput
                    value={riskDraft.maxTradeUsd}
                    onChangeText={(v) => {
                      setRiskDraft((d) => ({ ...d, maxTradeUsd: v }));
                      setRiskSettingsSaved(false);
                    }}
                    keyboardType="decimal-pad"
                    placeholder="Enter your maximum in USD"
                    placeholderTextColor="#64748B"
                    style={[s.input, { marginTop: 10, marginBottom: 0 }]}
                  />
                  <Text style={s.mutedSmall}>
                    Enter the positive USD amount you want as your maximum per
                    trade. Your available wallet balance and other risk checks
                    still apply.
                  </Text>
                </View>
                <View style={s.riskCard}>
                  <View
                    style={{
                      flexDirection: "row",
                      justifyContent: "space-between",
                      alignItems: "center",
                    }}
                  >
                    <Text style={s.feature}>MAXIMUM OPEN POSITIONS</Text>
                    <Text
                      style={{
                        color: "#00D9F5",
                        fontSize: 18,
                        fontWeight: "900",
                      }}
                    >
                      {maxOpenPositions}
                    </Text>
                  </View>
                  <Text style={s.mutedSmall}>
                    Choose the number of simultaneous positions. No preset
                    maximum is imposed by this setting.
                  </Text>
                  <TextInput
                    value={riskDraft.maxOpenPositions}
                    onChangeText={(v) => {
                      setRiskDraft((d) => ({ ...d, maxOpenPositions: v }));
                      setRiskSettingsSaved(false);
                    }}
                    keyboardType="number-pad"
                    placeholder="Maximum open positions"
                    placeholderTextColor="#64748B"
                    style={[s.input, { marginTop: 10, marginBottom: 0 }]}
                  />
                </View>
                <View style={s.riskCard}>
                  <View
                    style={{
                      flexDirection: "row",
                      justifyContent: "space-between",
                      alignItems: "center",
                    }}
                  >
                    <Text style={s.feature}>DAILY LOSS LIMIT</Text>
                    <Text
                      style={{
                        color: "#ff9aab",
                        fontSize: 18,
                        fontWeight: "900",
                      }}
                    >
                      {formatUsd(dailyLossLimitUsd)}
                    </Text>
                  </View>
                  <Text style={s.mutedSmall}>
                    Choose the daily realised-loss amount at which HUNTX should
                    stop opening trades. No preset dollar ceiling is imposed by
                    this setting.
                  </Text>
                  <TextInput
                    value={riskDraft.dailyLossLimitUsd}
                    onChangeText={(v) => {
                      setRiskDraft((d) => ({ ...d, dailyLossLimitUsd: v }));
                      setRiskSettingsSaved(false);
                    }}
                    keyboardType="decimal-pad"
                    placeholder="Daily loss limit in USD"
                    placeholderTextColor="#64748B"
                    style={[s.input, { marginTop: 10, marginBottom: 0 }]}
                  />
                </View>
                <View style={s.riskCard}>
                  <View
                    style={{
                      flexDirection: "row",
                      justifyContent: "space-between",
                      alignItems: "center",
                    }}
                  >
                    <Text style={s.feature}>DAILY PROFIT TARGET</Text>
                    <Text
                      style={{
                        color: "#65efb1",
                        fontSize: 18,
                        fontWeight: "900",
                      }}
                    >
                      {formatUsd(dailyProfitTargetUsd)}
                    </Text>
                  </View>
                  <Text style={s.mutedSmall}>
                    Choose your own daily realised-profit target. When reached,
                    HUNTX should stop opening new trades for the day.
                  </Text>
                  <TextInput
                    value={riskDraft.dailyProfitTargetUsd}
                    onChangeText={(v) => {
                      setRiskDraft((d) => ({ ...d, dailyProfitTargetUsd: v }));
                      setRiskSettingsSaved(false);
                    }}
                    keyboardType="decimal-pad"
                    placeholder="Daily profit target in USD"
                    placeholderTextColor="#64748B"
                    style={[s.input, { marginTop: 10, marginBottom: 0 }]}
                  />
                </View>
              </View>
              <Pressable
                style={[s.button, { marginTop: 4 }]}
                onPress={saveRiskDraft}
              >
                <Text style={s.btnText}>SAVE MY RISK LIMITS</Text>
              </Pressable>
              <Text style={s.scanStatus}>
                {riskSettingsSaved
                  ? "RISK PREFERENCES SAVED · " + riskSettingsScope
                  : "Edit your limits, then save them to your account."}
              </Text>
              <Text style={s.mutedSmall}>
                The server stores these limits and checks every BUY before
                preparing a Jupiter order. SELL orders remain available to
                reduce risk.
              </Text>
              <Text style={s.section}>OPEN POSITIONS & TRADE HISTORY</Text>
              <Text style={s.scanStatus}>{tradeHistoryStatus}</Text>
              <View
                style={{
                  flexDirection: "row",
                  justifyContent: "space-between",
                  alignItems: "center",
                  marginBottom: 8,
                }}
              >
                <Text style={s.feature}>ALL TRADE RECORDS</Text>
                <Pressable onPress={() => loadTradeHistory()}>
                  <Text
                    style={{
                      color: "#00D9F5",
                      fontSize: 10,
                      fontWeight: "900",
                    }}
                  >
                    REFRESH
                  </Text>
                </Pressable>
              </View>
              {tradeHistory.map((t, i) => (
                <Pressable
                  key={String(t.id || t.external_id || i)}
                  onPress={() => {
                    setSelectedTrade(t);
                    setTradeTimeframe("15m");
                  }}
                  style={s.tokenRow}
                >
                  {t.logo ? (
                    <Image
                      source={{ uri: t.logo }}
                      style={{ width: 36, height: 36, borderRadius: 18 }}
                    />
                  ) : (
                    <View style={s.tokenLogo}>
                      <Text style={s.check}>◈</Text>
                    </View>
                  )}
                  <View style={{ flex: 1 }}>
                    <Text style={s.feature}>
                      {t.symbol || t.name || "Unknown coin"}
                    </Text>
                    <Text style={s.mutedSmall}>
                      {String(t.side || "BUY").toUpperCase()} ·{" "}
                      {String(t.status || "UNKNOWN").toUpperCase()} ·{" "}
                      {t.opened_at || t.created_at || "Time unavailable"}
                    </Text>
                    <Text style={s.mutedSmall}>
                      Entry{" "}
                      {t.entry_price != null
                        ? "$" + Number(t.entry_price).toPrecision(8)
                        : "—"}{" "}
                      ·{" "}
                      {t.current_price != null
                        ? "Live $" + Number(t.current_price).toPrecision(8)
                        : "Exit " +
                          (t.exit_price != null
                            ? "$" + Number(t.exit_price).toPrecision(8)
                            : "OPEN")}
                    </Text>
                  </View>
                  <View style={{ alignItems: "flex-end" }}>
                    <Text
                      style={{
                        color:
                          Number(
                            t.status === "OPEN"
                              ? t.unrealized_pnl_usd
                              : t.pnl_usd || 0,
                          ) >= 0
                            ? "#00F5A0"
                            : "#FF3B6B",
                        fontWeight: "900",
                      }}
                    >
                      {t.status === "OPEN"
                        ? t.unrealized_pnl_usd == null
                          ? "—"
                          : (Number(t.unrealized_pnl_usd) >= 0 ? "+" : "") +
                            "$" +
                            Number(t.unrealized_pnl_usd).toFixed(2)
                        : t.pnl_usd == null
                          ? "—"
                          : (Number(t.pnl_usd) >= 0 ? "+" : "") +
                            "$" +
                            Number(t.pnl_usd).toFixed(2)}
                    </Text>
                    <Text style={s.mutedSmall}>
                      {t.status === "OPEN"
                        ? t.market_data_status === "LIVE"
                          ? (Number(t.unrealized_pnl_percent) >= 0 ? "+" : "") +
                            Number(t.unrealized_pnl_percent).toFixed(2) +
                            "% P/L"
                          : "LIVE PRICE N/A"
                        : "REALIZED P/L"}
                    </Text>
                    <Text style={s.mutedSmall}>CHART ›</Text>
                  </View>
                </Pressable>
              ))}
              {!tradeHistory.length && (
                <Text style={s.mutedSmall}>
                  No confirmed executions recorded yet. Each real executed
                  position will appear here with its actual entry. No demo
                  trades are shown.
                </Text>
              )}
              {selectedTrade && (
                <View
                  style={{
                    marginTop: 14,
                    padding: 12,
                    borderRadius: 13,
                    borderWidth: 1,
                    borderColor: "#1F1F2E",
                    backgroundColor: "#06060A",
                  }}
                >
                  <View style={{ flexDirection: "row", alignItems: "center" }}>
                    <View style={{ flex: 1 }}>
                      <Text style={s.h2}>
                        {selectedTrade.symbol ||
                          selectedTrade.name ||
                          "TRADE CHART"}
                      </Text>
                      <Text style={s.mutedSmall}>
                        {selectedTrade.chain_id || selectedTrade.chainId} ·{" "}
                        {String(selectedTrade.status || "").toUpperCase()}
                      </Text>
                    </View>
                    <Pressable onPress={() => setSelectedTrade(null)}>
                      <Text style={{ color: "#00D9F5", fontWeight: "900" }}>
                        CLOSE ✕
                      </Text>
                    </Pressable>
                  </View>
                  <Text style={s.mutedSmall}>
                    Recorded entry:{" "}
                    {selectedTrade.entry_price != null
                      ? "$" + Number(selectedTrade.entry_price).toPrecision(9)
                      : "Not recorded"}{" "}
                    · Quantity: {selectedTrade.quantity ?? "—"}
                  </Text>
                  <View
                    style={{
                      flexDirection: "row",
                      flexWrap: "wrap",
                      gap: 5,
                      marginTop: 10,
                    }}
                  >
                    {["1m", "5m", "15m", "30m", "1h", "4h", "12h", "1d"].map(
                      (f) => (
                        <Pressable
                          key={f}
                          onPress={() => setTradeTimeframe(f)}
                          style={{
                            paddingVertical: 7,
                            paddingHorizontal: 10,
                            borderRadius: 7,
                            borderWidth: 1,
                            borderColor:
                              tradeTimeframe === f ? "#7C3AED" : "#1F1F2E",
                            backgroundColor:
                              tradeTimeframe === f ? "#7C3AED" : "#0E0E16",
                          }}
                        >
                          <Text
                            style={{
                              color: "#F8FAFC",
                              fontSize: 10,
                              fontWeight: "900",
                            }}
                          >
                            {f}
                          </Text>
                        </Pressable>
                      ),
                    )}
                  </View>
                  <Text style={s.scanStatus}>{tradeChartStatus}</Text>
                  <View
                    style={{
                      height: 170,
                      marginTop: 8,
                      borderRadius: 10,
                      backgroundColor: "#0E0E16",
                      borderWidth: 1,
                      borderColor: "#1F1F2E",
                      padding: 7,
                      overflow: "hidden",
                    }}
                  >
                    {tradeCandles.length ? (
                      <View
                        style={{
                          height: 154,
                          flexDirection: "row",
                          alignItems: "stretch",
                          justifyContent: "space-between",
                          overflow: "hidden",
                        }}
                      >
                        {tradeCandles.slice(-65).map((c, i, visible) => {
                          const high = Math.max(
                              ...visible.map((x) => Number(x.high)),
                              Number(selectedTrade.entry_price || 0),
                            ),
                            low = Math.min(
                              ...visible.map((x) => Number(x.low)),
                              Number(selectedTrade.entry_price || Infinity),
                            ),
                            span =
                              high - low ||
                              Math.max(Math.abs(high) * 0.01, 1e-12),
                            y = (v) => 148 - ((Number(v) - low) / span) * 140,
                            top = Math.min(y(c.open), y(c.close)),
                            body = Math.max(
                              2,
                              Math.abs(y(c.open) - y(c.close)),
                            ),
                            color =
                              Number(c.close) >= Number(c.open)
                                ? "#00F5A0"
                                : "#FF3B6B";
                          return (
                            <View
                              key={String(c.time || i)}
                              style={{
                                flex: 1,
                                position: "relative",
                                height: 150,
                              }}
                            >
                              <View
                                style={{
                                  position: "absolute",
                                  left: "48%",
                                  top: y(c.high),
                                  height: Math.max(1, y(c.low) - y(c.high)),
                                  width: 1.2,
                                  backgroundColor: color,
                                }}
                              />
                              <View
                                style={{
                                  position: "absolute",
                                  left: "20%",
                                  top,
                                  height: body,
                                  width: "60%",
                                  backgroundColor: color,
                                }}
                              />
                            </View>
                          );
                        })}
                      </View>
                    ) : (
                      <Text
                        style={[
                          s.mutedSmall,
                          { textAlign: "center", marginTop: 55 },
                        ]}
                      >
                        {tradeChartStatus || "Waiting for candles…"}
                      </Text>
                    )}
                    {Number(selectedTrade.entry_price) > 0 &&
                      tradeCandles.length > 0 &&
                      (() => {
                        const visible = tradeCandles.slice(-65),
                          entry = Number(selectedTrade.entry_price),
                          hi = Math.max(
                            ...visible.map((x) => Number(x.high)),
                            entry,
                          ),
                          lo = Math.min(
                            ...visible.map((x) => Number(x.low)),
                            entry,
                          ),
                          top = 7 + (1 - (entry - lo) / (hi - lo || 1)) * 140;
                        return (
                          <View
                            pointerEvents="none"
                            style={{
                              position: "absolute",
                              left: 8,
                              right: 8,
                              top,
                              borderTopWidth: 1,
                              borderStyle: "dashed",
                              borderColor: "#F59E0B",
                            }}
                          />
                        );
                      })()}
                  </View>
                  <Text style={s.mutedSmall}>
                    Gold dashed line marks the recorded execution entry. Exit{" "}
                    {selectedTrade.exit_price != null
                      ? "$" + Number(selectedTrade.exit_price).toPrecision(9)
                      : "still open"}{" "}
                    · P/L{" "}
                    {selectedTrade.pnl_usd != null
                      ? formatUsd(selectedTrade.pnl_usd)
                      : "not realised"}
                    .
                  </Text>
                </View>
              )}
              <Text style={s.section}>AUTOMATION SAFETY</Text>
              {[
                "Phantom must approve every transaction",
                "Server checks user risk limits before each BUY order",
                "SELL remains available to reduce exposure",
                "Spider Wallet automation runs only while armed and verified server-side",
              ].map((x) => (
                <View style={s.row} key={x}>
                  <Text style={s.check}>◈</Text>
                  <Text style={s.feature}>{x}</Text>
                </View>
              ))}
              <Text style={s.mutedSmall}>
                BUY risk checks run on the server before an order is prepared.
                Trade history is written only after Jupiter reports success and
                Solana confirms the signed transaction. Unattended execution
                needs a separate managed Spider Wallet, premium access and a
                healthy configured backend worker.
              </Text>
            </View>
          )}
          {activeTab === "alerts" && (
            <View style={s.hero}>
              <Text style={s.h2}>ALERTS</Text>
              <View style={s.statusPanel}>
                <Text style={s.statusEyebrow}>NOTIFICATIONS</Text>
                <Text style={s.statusTitle}>
                  {notificationsEnabled ? "ALERTS ENABLED" : "ALERTS OFF"}
                </Text>
                <Text style={s.mutedSmall}>{notificationStatus}</Text>
                <Pressable style={s.button} onPress={enableNotifications}>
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
            <>
              <View style={s.hero}>
                <Text style={s.h2}>HUNTX ACCOUNT</Text>
                <Text style={s.muted}>
                  {authUser
                    ? "Signed in as " + (authUser.email || "HUNTX member")
                    : "Sign in or create an account to start your research trial and sync your access."}
                </Text>
                {trial && !paid && (
                  <View
                    style={[
                      s.statusPanel,
                      { marginTop: 12, borderColor: "#7C3AED" },
                    ]}
                  >
                    <Text style={s.statusEyebrow}>
                      YOUR 10-DAY TRIAL · DAILY SIGNALS
                    </Text>
                    <Text style={s.statusTitle}>
                      10:00 AM + 7:00 PM LOCAL TIME
                    </Text>
                    <Text style={s.mutedSmall}>
                      Two daily high-priority market-signal slots. HUNTX uses
                      your device time zone and only shows real, liquid,
                      unflagged technical setups. A slot may remain empty when
                      no setup qualifies.
                    </Text>
                    <Text style={s.scanStatus}>{trialSignalStatus}</Text>
                    {trialRecommendations.map((item) => (
                      <View
                        key={item.slot}
                        style={{
                          paddingVertical: 8,
                          borderBottomWidth: 1,
                          borderBottomColor: "#26354d",
                        }}
                      >
                        <Text style={s.feature}>
                          {item.slot} ·{" "}
                          {item.signal?.symbol || "No qualifying signal"}
                        </Text>
                        <Text style={s.mutedSmall}>
                          {item.signal
                            ? String(item.signal.setup || "").replace(
                                "_",
                                " ",
                              ) +
                              " · " +
                              String(item.signal.timeframe || "1h") +
                              " · Liquidity $" +
                              Number(
                                item.signal.liquidityUsd || 0,
                              ).toLocaleString()
                            : "No verified high-priority setup was available at the last check."}
                        </Text>
                      </View>
                    ))}
                  </View>
                )}
                <View style={s.statusPanel}>
                  <Text style={s.statusEyebrow}>ACCOUNT ACCESS</Text>
                  <Text style={s.statusTitle}>{authStatus}</Text>
                  <Text style={s.mutedSmall}>
                    {paid
                      ? "All standard and premium features are enabled."
                      : trial
                        ? "Your 10-day trial includes discovery, research, portfolio tools and two daily high-priority signal recommendations at 10:00 AM and 7:00 PM in your local time zone. Full signal feed and trading remain premium."
                        : "Sign in to check your account entitlement."}
                  </Text>
                </View>
                <Pressable
                  style={s.button}
                  onPress={() => {
                    setAuthUrl(AUTH_URL);
                    setAuthOpen(true);
                  }}
                >
                  <Text style={s.btnText}>
                    {authUser
                      ? "MANAGE ACCOUNT / SIGN OUT"
                      : "SIGN IN / CREATE ACCOUNT"}
                  </Text>
                </Pressable>
                <View
                  style={[
                    s.statusPanel,
                    { marginTop: 12, borderColor: "#7C3AED" },
                  ]}
                >
                  <Text style={s.statusEyebrow}>
                    HUNTX PREMIUM SUBSCRIPTION
                  </Text>
                  <Text style={s.statusTitle}>
                    {paid ? "PREMIUM ACCESS ACTIVE" : "UNLOCK PREMIUM FEATURES"}
                  </Text>
                  <Text style={s.mutedSmall}>
                    Secure hosted checkout. Premium access is granted only after
                    the backend verifies the payment provider's signed
                    subscription event.
                  </Text>
                  <Pressable
                    style={[
                      s.button,
                      { marginTop: 10, opacity: billingBusy ? 0.55 : 1 },
                    ]}
                    disabled={billingBusy || paid || !authToken}
                    onPress={startSubscriptionCheckout}
                  >
                    <Text style={s.btnText}>
                      {billingBusy
                        ? "PLEASE WAIT"
                        : paid
                          ? "SUBSCRIPTION ACTIVE"
                          : "SUBSCRIBE TO HUNTX PREMIUM"}
                    </Text>
                  </Pressable>
                  <Pressable
                    style={[
                      s.button,
                      {
                        marginTop: 8,
                        backgroundColor: "#101b31",
                        borderColor: "#46608b",
                      },
                    ]}
                    disabled={billingBusy || !authToken}
                    onPress={refreshBillingStatus}
                  >
                    <Text style={s.btnText}>REFRESH SUBSCRIPTION STATUS</Text>
                  </Pressable>
                  <Pressable
                    style={[
                      s.button,
                      {
                        marginTop: 8,
                        backgroundColor: "#101b31",
                        borderColor: "#46608b",
                      },
                    ]}
                    disabled={billingBusy || !authToken}
                    onPress={openBillingPortal}
                  >
                    <Text style={s.btnText}>MANAGE / CANCEL SUBSCRIPTION</Text>
                  </Pressable>
                  <Text style={s.scanStatus}>{billingStatus}</Text>
                </View>
                <View
                  style={[
                    s.statusPanel,
                    { marginTop: 12, borderColor: "#00D9F5" },
                  ]}
                >
                  <Text style={s.statusEyebrow}>
                    PLATFORM TRADING FEES · 1% · ACCOUNT REPORT
                  </Text>
                  <Text style={s.statusTitle}>
                    {feeSummary
                      ? "TOTAL COLLECTED " +
                        formatUsd(Number(feeSummary.total_collected_usd || 0))
                      : "FEE REPORTING NOT LOADED"}
                  </Text>
                  <Text style={s.mutedSmall}>
                    Confirmed platform fees on Solana, Ethereum and BNB Chain.
                    Pending fees are not counted as collected. Every collected
                    record includes transaction ID, chain, trade ID, amount,
                    currency, timestamp and receiving wallet.
                  </Text>
                  {feeHistory.slice(0, 8).map((fee) => (
                    <View
                      key={String(fee.id)}
                      style={{
                        paddingVertical: 6,
                        borderBottomWidth: 1,
                        borderBottomColor: "#1F1F2E",
                      }}
                    >
                      <Text style={s.feature}>
                        {String(fee.chain || "").toUpperCase()} ·{" "}
                        {String(fee.side || "")} · {String(fee.status || "")}
                      </Text>
                      <Text style={s.mutedSmall}>
                        {fee.fee_amount != null
                          ? String(fee.fee_amount) +
                            " " +
                            String(fee.currency || "")
                          : "—"}
                        {fee.fee_usd != null
                          ? " · " + formatUsd(Number(fee.fee_usd))
                          : ""}
                        {" · RECEIVING "}
                        {String(fee.receiving_wallet || "").slice(0, 6)}…
                        {String(fee.receiving_wallet || "").slice(-4)}
                      </Text>
                      <Text selectable style={s.mutedSmall}>
                        TX {fee.fee_tx_id || "PENDING"} · TRADE #
                        {String(fee.trade_id || "")}
                      </Text>
                    </View>
                  ))}
                  <Pressable
                    style={[
                      s.button,
                      {
                        marginTop: 8,
                        backgroundColor: "#101b31",
                        borderColor: "#46608b",
                      },
                    ]}
                    disabled={!authToken}
                    onPress={() => loadMyFees(authToken)}
                  >
                    <Text style={s.btnText}>REFRESH FEE HISTORY</Text>
                  </Pressable>
                  <Text style={s.scanStatus}>{feeStatusText}</Text>
                </View>
                <View style={[s.statusPanel, { marginTop: 12 }]}>
                  <Text style={s.statusEyebrow}>DEVICE NOTIFICATIONS</Text>
                  <Text style={s.statusTitle}>
                    {notificationsEnabled
                      ? "ALERTS ENABLED"
                      : "ALERTS DISABLED"}
                  </Text>
                  <Text style={s.mutedSmall}>
                    Enable local reminders and register this device for remote
                    HUNTX alerts. Remote signal, trade and trial notifications
                    require the buyer's Expo EAS project configuration and the
                    notification worker.
                  </Text>
                  <Pressable
                    style={[s.button, { marginTop: 10 }]}
                    onPress={enableNotifications}
                  >
                    <Text style={s.btnText}>
                      {notificationsEnabled
                        ? "REFRESH NOTIFICATION PERMISSION"
                        : "ENABLE HUNTX ALERTS"}
                    </Text>
                  </Pressable>
                  <Text style={s.scanStatus}>{notificationStatus}</Text>
                </View>
              </View>
              <Text style={s.section}>
                STANDARD ACCESS{" "}
                {trial && !paid ? "· " + daysLeft + " DAYS LEFT" : ""}
              </Text>
              {standard.map((x, i) => (
                <View style={s.row} key={x}>
                  <Text style={s.check}>◈</Text>
                  <Text style={s.feature}>{x}</Text>
                  <Text style={s.status}>
                    {allowed ? "AVAILABLE" : "LOCKED"}
                  </Text>
                </View>
              ))}
              {!allowed && (
                <View style={s.lock}>
                  <Text style={s.h2}>Trial ended</Text>
                  <Text style={s.muted}>
                    Subscribe to restore standard access and unlock premium
                    trading tools.
                  </Text>
                </View>
              )}
              <Text style={s.section}>TRADING PREMIUM</Text>
              {premium.map((x) => (
                <View style={s.row} key={x}>
                  <Text style={s.check}>✦</Text>
                  <Text style={s.feature}>{x}</Text>
                  <Text style={s.status}>{paid ? "ACTIVE" : "PAID"}</Text>
                </View>
              ))}
              <Text style={s.mutedSmall}>
                Premium access is granted only after verified subscription
                confirmation from the Stripe webhook. Paid plans remain locked
                until the backend Stripe keys and price ID are configured.
              </Text>
              <Text style={s.foot}>
                The 10-day trial is tracked by the HUNTX backend after verified
                email sign-in. Stripe subscriptions activate after the buyer
                configures the Stripe keys. Wallet-approved Jupiter swaps need
                the Phantom SDK key; unattended Spider Wallet trading needs
                Privy, Jupiter API and worker configuration.
              </Text>
            </>
          )}
        </ScrollView>
      </View>
      <Modal
        visible={authOpen}
        animationType="slide"
        onRequestClose={() => setAuthOpen(false)}
      >
        <SafeAreaView style={{ flex: 1, backgroundColor: "#06060A" }}>
          <View
            style={{
              height: 48,
              flexDirection: "row",
              alignItems: "center",
              justifyContent: "space-between",
              paddingHorizontal: 14,
              borderBottomWidth: 1,
              borderBottomColor: "#1F1F2E",
            }}
          >
            <Text
              style={{ color: "#F8FAFC", fontWeight: "900", letterSpacing: 1 }}
            >
              HUNTX ACCOUNT
            </Text>
            <Pressable onPress={() => setAuthOpen(false)}>
              <Text style={{ color: "#00D9F5", fontWeight: "900", padding: 8 }}>
                CLOSE
              </Text>
            </Pressable>
          </View>
          <WebView
            source={{ uri: authUrl }}
            javaScriptEnabled
            domStorageEnabled
            sharedCookiesEnabled
            thirdPartyCookiesEnabled
            originWhitelist={["*"]}
            onMessage={handleAuthMessage}
          />
        </SafeAreaView>
      </Modal>
      <View style={s.navWrap} pointerEvents="box-none">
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
      </View>
    </SafeAreaView>
  );
}

class StartupErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }
  static getDerivedStateFromError(error) {
    return { error };
  }
  componentDidCatch(error, info) {
    console.error("HUNTX startup render error:", error, info?.componentStack);
  }
  render() {
    if (this.state.error) {
      return (
        <SafeAreaView style={s.root}>
          <View style={{ flex: 1, justifyContent: "center", padding: 24 }}>
            <BrandLogo />
            <Text style={[s.h2, { marginTop: 24 }]}>Startup error caught</Text>
            <Text style={[s.muted, { marginTop: 10 }]}>
              The app opened, but a screen failed to load. This diagnostic
              screen keeps the app open so the error can be identified.
            </Text>
            <Text
              selectable
              style={{ color: "#ffb5b5", marginTop: 18, fontSize: 12 }}
            >
              {String(this.state.error?.message || this.state.error)}
            </Text>
          </View>
        </SafeAreaView>
      );
    }
    return this.props.children;
  }
}
const phantomConfig = {
  redirectURI: ExpoLinking.createURL(""),
  sdkKey:
    process.env.EXPO_PUBLIC_PHANTOM_SDK_KEY ||
    "huntx-ai-sdk-key-not-configured",
  autoShowLoginIfNeeded: false,
};
export default function App() {
  return (
    <StartupErrorBoundary>
      <PhantomProvider config={phantomConfig}>
        <AppContent />
      </PhantomProvider>
    </StartupErrorBoundary>
  );
}

const spider = StyleSheet.create({
  container: {
    width: 100,
    height: 94,
    alignItems: "center",
    justifyContent: "center",
  },
  legAssembly: {
    position: "absolute",
    left: 20,
    top: 43,
    width: 60,
    height: 8,
    justifyContent: "center",
  },
  upperLeg: {
    position: "absolute",
    left: 29,
    top: 2,
    width: 20,
    height: 3,
    borderRadius: 3,
    backgroundColor: "#171b22",
    shadowColor: "#05070b",
    shadowOpacity: 0.75,
    shadowRadius: 2,
    elevation: 2,
  },
  kneeJoint: {
    position: "absolute",
    left: 46,
    top: 0,
    width: 7,
    height: 7,
    borderRadius: 4,
    backgroundColor: "#343943",
    borderWidth: 1,
    borderColor: "#080a0e",
    zIndex: 2,
  },
  lowerLeg: {
    position: "absolute",
    left: 49,
    top: 2,
    width: 20,
    height: 2.5,
    borderRadius: 3,
    backgroundColor: "#20242c",
    transformOrigin: "left center",
  },
  foot: {
    position: "absolute",
    left: 66,
    top: 0,
    width: 5,
    height: 5,
    borderRadius: 3,
    backgroundColor: "#11151b",
  },
  body: {
    position: "absolute",
    width: 54,
    height: 48,
    alignItems: "center",
    justifyContent: "center",
    zIndex: 5,
  },
  abdomenOuter: {
    position: "absolute",
    left: 5,
    top: 13,
    width: 34,
    height: 27,
    borderRadius: 18,
    backgroundColor: "#08090d",
    borderWidth: 1.5,
    borderColor: "#34343c",
    shadowColor: "#000000",
    shadowOpacity: 0.9,
    shadowRadius: 5,
    elevation: 5,
    transform: [{ rotate: "-18deg" }],
  },
  hourglassTop: {
    position: "absolute",
    left: 12,
    top: 4,
    width: 0,
    height: 0,
    borderLeftWidth: 5,
    borderRightWidth: 5,
    borderBottomWidth: 8,
    borderLeftColor: "transparent",
    borderRightColor: "transparent",
    borderBottomColor: "#FF3B6B",
  },
  hourglassBottom: {
    position: "absolute",
    left: 12,
    top: 12,
    width: 0,
    height: 0,
    borderLeftWidth: 5,
    borderRightWidth: 5,
    borderTopWidth: 8,
    borderLeftColor: "transparent",
    borderRightColor: "transparent",
    borderTopColor: "#FF3B6B",
  },
  abdomenInner: {
    position: "absolute",
    left: 5,
    top: 4,
    width: 23,
    height: 17,
    borderRadius: 12,
    backgroundColor: "#17191f",
    borderWidth: 1,
    borderColor: "#48434b",
  },
  abdomenGlint: {
    position: "absolute",
    left: 8,
    top: 5,
    width: 11,
    height: 4,
    borderRadius: 5,
    backgroundColor: "#a8a3a8",
    opacity: 0.42,
  },
  waist: {
    position: "absolute",
    left: 33,
    top: 22,
    width: 10,
    height: 9,
    borderRadius: 6,
    backgroundColor: "#17191f",
    borderWidth: 1,
    borderColor: "#48434b",
  },
  head: {
    position: "absolute",
    left: 37,
    top: 11,
    width: 18,
    height: 19,
    borderRadius: 10,
    backgroundColor: "#0d1016",
    borderWidth: 1.5,
    borderColor: "#3b3a42",
    shadowColor: "#000000",
    shadowOpacity: 0.85,
    shadowRadius: 4,
    elevation: 4,
  },
  headShine: {
    position: "absolute",
    left: 3,
    top: 2,
    width: 8,
    height: 4,
    borderRadius: 5,
    backgroundColor: "#aaa4ad",
    opacity: 0.45,
  },
  eyeRow: {
    position: "absolute",
    left: 3,
    top: 8,
    flexDirection: "row",
    gap: 4,
  },
  eye: {
    width: 3,
    height: 3,
    borderRadius: 2,
    backgroundColor: "#FF3B6B",
    shadowColor: "#FF3B6B",
    shadowOpacity: 1,
    shadowRadius: 3,
  },
  cheliceraLeft: {
    position: "absolute",
    left: 39,
    top: 28,
    width: 3,
    height: 7,
    borderRadius: 3,
    backgroundColor: "#191d24",
    transform: [{ rotate: "20deg" }],
  },
  cheliceraRight: {
    position: "absolute",
    left: 49,
    top: 28,
    width: 3,
    height: 7,
    borderRadius: 3,
    backgroundColor: "#71f5ff",
    transform: [{ rotate: "-20deg" }],
  },
  shadow: {
    position: "absolute",
    left: 24,
    top: 72,
    width: 52,
    height: 10,
    borderRadius: 30,
    backgroundColor: "#01060c",
    opacity: 0.55,
  },
});

const s = StyleSheet.create({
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
  iconLabel: {
    color: "#64748B",
    fontSize: 7,
    fontWeight: "900",
    letterSpacing: 0.4,
  },
  radarBar: { marginBottom: 8 },
  segmentRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 6,
    marginTop: 8,
    marginBottom: 4,
  },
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
  segPillText: {
    color: "#64748B",
    fontSize: 10,
    fontWeight: "900",
    letterSpacing: 0.6,
  },
  segPillTextActive: { color: "#F8FAFC" },
  quickLinks: { flexDirection: "row", flexWrap: "wrap", gap: 6, marginTop: 8 },
  ctaWrap: {
    minHeight: 44,
    borderRadius: 12,
    overflow: "hidden",
    justifyContent: "center",
  },
  ctaGrad: {
    minHeight: 44,
    paddingHorizontal: 16,
    borderRadius: 12,
    alignItems: "center",
    justifyContent: "center",
  },
  ctaText: {
    color: "#F8FAFC",
    fontSize: 12,
    fontWeight: "900",
    letterSpacing: 0.8,
  },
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
  chartTools: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    marginTop: 8,
  },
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
  riskGrid: {
    flexDirection: "row",
    flexWrap: "wrap",
    justifyContent: "space-between",
    marginBottom: 4,
  },
  riskCard: {
    width: "48.5%",
    minWidth: 0,
    padding: 11,
    backgroundColor: "#0E0E16",
    borderWidth: 1,
    borderColor: "#1F1F2E",
    borderRadius: 12,
    marginBottom: 8,
  },
  navWrap: {
    position: "absolute",
    left: 0,
    right: 0,
    bottom: 0,
    paddingHorizontal: 12,
    paddingBottom: Platform.OS === "ios" ? 20 : 10,
  },
  root: {
    flex: 1,
    width: "100%",
    backgroundColor: "#06060A",
    overflow: "hidden",
  },
  pageKicker: {
    color: "#00D9F5",
    fontSize: 9,
    fontWeight: "900",
    letterSpacing: 2,
    marginTop: 8,
    marginBottom: 8,
  },
  bottomNav: {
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
  navItem: {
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
  navItemActive: {
    backgroundColor: "#141420",
    borderWidth: 1,
    borderColor: "#7C3AED",
  },
  navGlyph: { color: "#64748B", fontSize: 16, fontWeight: "900" },
  navGlyphCenter: { color: "#00D9F5", fontSize: 22 },
  navLabel: {
    color: "#64748B",
    fontSize: 8,
    fontWeight: "900",
    letterSpacing: 0.3,
  },
  navTextActive: { color: "#F8FAFC" },
  statusPanel: {
    padding: 14,
    marginTop: 18,
    borderRadius: 14,
    borderWidth: 1,
    borderColor: "#1F1F2E",
    backgroundColor: "#0E0E16",
  },
  statusEyebrow: {
    color: "#64748B",
    fontSize: 9,
    fontWeight: "900",
    letterSpacing: 1.5,
  },
  statusTitle: {
    color: "#F59E0B",
    fontSize: 18,
    fontWeight: "900",
    marginTop: 7,
    marginBottom: 7,
  },
  pad: { padding: 16, paddingBottom: 130, width: "100%", alignSelf: "stretch" },
  brandRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
    marginBottom: 4,
  },
  appMark: { width: 46, height: 46, borderRadius: 12 },
  logo: { fontSize: 31, fontWeight: "900", color: "#F8FAFC", letterSpacing: 2 },
  sub: { color: "#64748B", fontSize: 10, letterSpacing: 2, marginBottom: 20 },
  hero: {
    width: "100%",
    minWidth: 0,
    alignSelf: "stretch",
    backgroundColor: "#0E0E16",
    borderColor: "#1F1F2E",
    borderWidth: 1,
    borderRadius: 20,
    padding: 16,
    marginBottom: 18,
    overflow: "hidden",
  },
  h1: { fontSize: 25, fontWeight: "800", color: "#F8FAFC", marginBottom: 8 },
  muted: { color: "#64748B", lineHeight: 20 },
  radar: {
    height: 350,
    backgroundColor: "#06060A",
    borderRadius: 8,
    marginTop: 18,
    overflow: "hidden",
    position: "relative",
    borderWidth: 1,
    borderColor: "#1F1F2E",
  },
  sourcePage: {
    position: "absolute",
    left: 5,
    right: 5,
    top: 5,
    bottom: 23,
    opacity: 0.98,
  },
  sourceLine: {
    color: "#9b9baa",
    fontSize: 7,
    lineHeight: 17,
    fontFamily: "monospace",
    borderBottomWidth: 1,
    borderBottomColor: "#24202d66",
  },
  sourceHot: { color: "#ffd5fa", backgroundColor: "#852273" },
  sourceBlue: { color: "#c4e6ff", backgroundColor: "#164b88" },
  sourceViolet: { color: "#e0c6ff", backgroundColor: "#53258a" },
  sourceOrange: { color: "#ffe0c4", backgroundColor: "#8a4526" },
  webThread: {
    position: "absolute",
    height: 1,
    transformOrigin: "left center",
  },
  webNode: {
    position: "absolute",
    width: 4,
    height: 4,
    marginLeft: -2,
    marginTop: -2,
    borderWidth: 1,
    borderRadius: 3,
  },
  textHighlight: {
    position: "absolute",
    height: 5,
    opacity: 0.38,
    borderWidth: 1,
    borderColor: "#e9aaff",
  },
  spiderTrace: {
    position: "absolute",
    left: 0,
    top: 0,
    width: 23,
    height: 22,
    zIndex: 6,
  },
  scanBeam: {
    position: "absolute",
    left: 0,
    top: 30,
    width: 170,
    height: 2,
    backgroundColor: "#00D9F5",
    opacity: 0.9,
    shadowColor: "#00D9F5",
    shadowOpacity: 1,
    shadowRadius: 8,
  },
  scan: {
    position: "absolute",
    bottom: 9,
    left: 0,
    right: 0,
    textAlign: "center",
    color: "#00D9F5",
    fontSize: 9,
    letterSpacing: 1.3,
  },
  section: {
    color: "#00D9F5",
    fontWeight: "800",
    letterSpacing: 1.5,
    marginTop: 18,
    marginBottom: 10,
  },
  row: {
    flexDirection: "row",
    alignItems: "center",
    paddingVertical: 14,
    borderBottomColor: "#1F1F2E",
    borderBottomWidth: 1,
  },
  check: { color: "#00D9F5", fontSize: 18, width: 28 },
  input: {
    color: "#F8FAFC",
    borderColor: "#1F1F2E",
    borderWidth: 1,
    borderRadius: 10,
    padding: 12,
    marginTop: 12,
    marginBottom: 10,
  },
  searchRow: {
    width: "100%",
    minWidth: 0,
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    marginTop: 12,
  },
  scanButton: {
    backgroundColor: "#7C3AED",
    paddingHorizontal: 15,
    paddingVertical: 14,
    borderRadius: 10,
  },
  walletStats: {
    width: "100%",
    minWidth: 0,
    flexDirection: "row",
    gap: 6,
    marginTop: 14,
  },
  walletStat: {
    flex: 1,
    backgroundColor: "#0E0E16",
    borderColor: "#1F1F2E",
    borderWidth: 1,
    borderRadius: 10,
    padding: 10,
  },
  walletStatValue: {
    color: "#F8FAFC",
    fontSize: 18,
    fontWeight: "900",
    fontVariant: ["tabular-nums"],
  },
  scanStatus: {
    color: "#00D9F5",
    fontSize: 10,
    letterSpacing: 1,
    marginTop: 12,
    marginBottom: 8,
  },
  tokenRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    paddingVertical: 10,
    borderBottomColor: "#1F1F2E",
    borderBottomWidth: 1,
  },
  tokenLogo: {
    width: 38,
    height: 38,
    borderRadius: 19,
    backgroundColor: "#10283b",
    alignItems: "center",
    justifyContent: "center",
  },
  mutedSmall: { color: "#64748B", fontSize: 10, marginTop: 3 },
  feature: {
    color: "#F8FAFC",
    fontWeight: "600",
    flex: 1,
    fontVariant: ["tabular-nums"],
  },
  status: { color: "#64748B", fontSize: 9, fontWeight: "800" },
  lock: {
    padding: 16,
    backgroundColor: "#0E0E16",
    borderRadius: 14,
    marginTop: 12,
  },
  h2: { color: "#F8FAFC", fontSize: 19, fontWeight: "bold", marginBottom: 5 },
  button: {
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
  btnText: { color: "#06101b", fontWeight: "900" },
  foot: { color: "#64748B", fontSize: 11, lineHeight: 17, marginTop: 20 },
});
