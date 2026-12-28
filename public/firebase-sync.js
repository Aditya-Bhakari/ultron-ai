/**
 * ULTRON Cloud Sync — Firebase Auth (Google Sign-In) & Firestore Enterprise (ultron-db).
 * Follows strict owner-scoped queries (where('ownerId', '==', uid)), deferred sign-in on save,
 * localhost normalization, embedded-frame fallback link, and structured FirestoreErrorInfo logging.
 */

import { initializeApp } from "https://www.gstatic.com/firebasejs/11.1.0/firebase-app.js";
import {
  GoogleAuthProvider,
  getAuth,
  onAuthStateChanged,
  signInWithPopup,
  signOut,
} from "https://www.gstatic.com/firebasejs/11.1.0/firebase-auth.js";
import {
  addDoc,
  collection,
  deleteDoc,
  doc,
  getDocs,
  getFirestore,
  onSnapshot,
  query,
  serverTimestamp,
  setDoc,
  updateDoc,
  where,
  writeBatch,
} from "https://www.gstatic.com/firebasejs/11.1.0/firebase-firestore.js";

export const OperationType = {
  CREATE: "create",
  UPDATE: "update",
  DELETE: "delete",
  LIST: "list",
  GET: "get",
  WRITE: "write",
};

let app = null;
let auth = null;
let db = null;
let unsubs = [];
let configError = "";

export async function initFirebase() {
  // Normalize 127.0.0.1 -> localhost because Firebase Auth rejects IPv4 loopback redirects.
  const standaloneUrl = new URL(window.location.href);
  if (standaloneUrl.hostname === "127.0.0.1") {
    standaloneUrl.hostname = "localhost";
    window.location.replace(standaloneUrl.toString());
    return { redirecting: true };
  }

  try {
    const resp = await fetch("/firebase-applet-config.json", { cache: "no-store" });
    if (!resp.ok) throw new Error("Missing Firebase config");
    const cfg = await resp.json();
    app = initializeApp(cfg);
    auth = getAuth(app);
    db = getFirestore(app, cfg.firestoreDatabaseId);
    return { ready: true, projectId: cfg.projectId, databaseId: cfg.firestoreDatabaseId };
  } catch (err) {
    configError = err instanceof Error ? err.message : String(err);
    return { ready: false, error: configError };
  }
}

export function getAuthInstance() {
  return auth;
}

export function getCurrentUser() {
  return auth?.currentUser || null;
}

export function handleFirestoreError(error, operationType, path) {
  const u = auth?.currentUser;
  const errInfo = {
    error: error instanceof Error ? error.message : String(error),
    operationType,
    path,
    authInfo: {
      userId: u?.uid || null,
      email: u?.email || null,
      emailVerified: u?.emailVerified ?? null,
      isAnonymous: u?.isAnonymous ?? null,
      tenantId: u?.tenantId || null,
      providerInfo: (u?.providerData || []).map((p) => ({
        providerId: p.providerId || null,
        email: p.email || null,
      })),
    },
  };
  console.error("Firestore Error:", JSON.stringify(errInfo));
  throw new Error(JSON.stringify(errInfo));
}

export function watchAuth(onChange) {
  if (!auth) return;
  onAuthStateChanged(auth, (user) => {
    unsubs.forEach((fn) => {
      try {
        fn();
      } catch {
        // ignore
      }
    });
    unsubs = [];
    onChange(user);
  });
}

export async function signInWithGoogle() {
  if (!auth) throw new Error(configError || "Authentication not initialized.");
  const standaloneUrl = new URL(window.location.href);
  if (standaloneUrl.hostname === "127.0.0.1") {
    standaloneUrl.hostname = "localhost";
    window.location.replace(standaloneUrl.toString());
    return null;
  }
  const provider = new GoogleAuthProvider();
  try {
    const res = await signInWithPopup(auth, provider);
    return res.user;
  } catch (err) {
    const code = err?.code || "";
    if (
      code === "auth/popup-blocked" ||
      code === "auth/popup-closed-by-user" ||
      code === "auth/cancelled-popup-request" ||
      code === "auth/unauthorized-domain"
    ) {
      const wrapped = new Error(
        `Sign-in window could not complete (${code}). Open this app directly in a browser tab to sign in.`
      );
      wrapped.needsStandaloneLink = true;
      wrapped.standaloneUrl = standaloneUrl.toString();
      throw wrapped;
    }
    throw err;
  }
}

export async function signOutUser() {
  if (!auth) return;
  await signOut(auth);
}

export async function ensureSignedIn() {
  const existing = auth?.currentUser;
  if (existing) return existing;
  return await signInWithGoogle();
}

export function subscribeOwnerCollections(uid, handlers) {
  if (!db || !uid) return;

  const watch = (colName, onData) => {
    const q = query(collection(db, colName), where("ownerId", "==", uid));
    const u = onSnapshot(
      q,
      (snap) => {
        const items = snap.docs.map((d) => ({ id: d.id, ...d.data() }));
        onData(items);
      },
      (err) => handleFirestoreError(err, OperationType.LIST, colName)
    );
    unsubs.push(u);
  };

  watch("memories", handlers.onMemories);
  watch("projects", handlers.onProjects);
  watch("tasks", handlers.onTasks);
  watch("conversations", handlers.onConversations);
  watch("messages", handlers.onMessages);
  watch("documents", handlers.onDocuments);
  watch("activityLogs", handlers.onActivity);

  const prefRef = doc(db, "preferences", uid);
  unsubs.push(
    onSnapshot(
      prefRef,
      (snap) => {
        if (snap.exists()) handlers.onPreferences(snap.data());
      },
      (err) => handleFirestoreError(err, OperationType.GET, `preferences/${uid}`)
    )
  );
}

export async function seedOwnerWorkspaceIfEmpty(uid, seed) {
  try {
    const memSnap = await getDocs(query(collection(db, "memories"), where("ownerId", "==", uid)));
    if (!memSnap.empty) return false;
  } catch (err) {
    handleFirestoreError(err, OperationType.LIST, "memories");
  }

  const batch = writeBatch(db);
  for (const m of seed.memories) {
    const ref = doc(collection(db, "memories"));
    batch.set(ref, {
      ownerId: uid,
      layer: m.layer,
      category: m.category.slice(0, 60),
      memoryKey: (m.memoryKey || "").slice(0, 60),
      title: m.title.slice(0, 120),
      content: m.content.slice(0, 4000),
      tags: (m.tags || []).map((t) => String(t).trim().slice(0, 32)).filter(Boolean).slice(0, 15),
      confidence: m.confidence,
      pinned: Boolean(m.pinned),
      createdAt: serverTimestamp(),
      updatedAt: serverTimestamp(),
    });
  }
  for (const p of seed.projects) {
    const ref = doc(collection(db, "projects"));
    batch.set(ref, {
      ownerId: uid,
      slug: p.slug.slice(0, 80),
      name: p.name.slice(0, 100),
      category: p.category.slice(0, 60),
      status: p.status.slice(0, 60),
      progress: Math.round(Math.max(0, Math.min(100, Number(p.progress) || 0))),
      description: p.description.slice(0, 1000),
      techStack: (p.techStack || []).map((t) => String(t).trim().slice(0, 60)).filter(Boolean).slice(0, 20),
      inspectionNote: (p.inspectionNote || "").slice(0, 600),
      createdAt: serverTimestamp(),
      updatedAt: serverTimestamp(),
    });
  }
  for (const t of seed.tasks) {
    const ref = doc(collection(db, "tasks"));
    batch.set(ref, {
      ownerId: uid,
      title: t.title.slice(0, 200),
      notes: (t.notes || "").slice(0, 1000),
      category: t.category.slice(0, 50),
      priority: t.priority,
      dueDate: (t.dueDate || "").slice(0, 20),
      completed: false,
      createdAt: serverTimestamp(),
      updatedAt: serverTimestamp(),
    });
  }

  const convRef = doc(collection(db, "conversations"));
  batch.set(convRef, {
    ownerId: uid,
    title: "ULTRON Initialization",
    pinned: true,
    language: "en",
    createdAt: serverTimestamp(),
    updatedAt: serverTimestamp(),
  });

  const prefRef = doc(db, "preferences", uid);
  batch.set(prefRef, {
    ownerId: uid,
    ...seed.settings,
    updatedAt: serverTimestamp(),
  });

  const logRef = doc(collection(db, "activityLogs"));
  batch.set(logRef, {
    ownerId: uid,
    eventType: "system.init",
    severity: "info",
    message: "ULTRON cloud workspace initialized for Aditya Rajendra Bhakari.",
    createdAt: serverTimestamp(),
  });

  try {
    await batch.commit();
    // Create welcome message AFTER parent conversation exists (satisfies rules exists()/get() check)
    await addDoc(collection(db, "messages"), {
      ownerId: uid,
      conversationId: convRef.id,
      role: "assistant",
      content: seed.welcomeText.slice(0, 12000),
      provider: "system",
      model: "init",
      isOffline: false,
      memCount: seed.memories.length,
      docCount: 0,
      latencyMs: 1,
      createdAt: serverTimestamp(),
    });
    return true;
  } catch (err) {
    handleFirestoreError(err, OperationType.WRITE, "seed_batch");
  }
}

export async function createRecord(colName, payload) {
  const user = await ensureSignedIn();
  try {
    const data = {
      ownerId: user.uid,
      ...payload,
      createdAt: serverTimestamp(),
      ...(colName === "messages" || colName === "documents" || colName === "activityLogs"
        ? {}
        : { updatedAt: serverTimestamp() }),
    };
    const ref = await addDoc(collection(db, colName), data);
    return ref.id;
  } catch (err) {
    handleFirestoreError(err, OperationType.CREATE, colName);
  }
}

export async function updateRecord(colName, docId, payload) {
  await ensureSignedIn();
  try {
    await updateDoc(doc(db, colName, docId), {
      ...payload,
      updatedAt: serverTimestamp(),
    });
  } catch (err) {
    handleFirestoreError(err, OperationType.UPDATE, `${colName}/${docId}`);
  }
}

export async function deleteRecord(colName, docId) {
  await ensureSignedIn();
  try {
    await deleteDoc(doc(db, colName, docId));
  } catch (err) {
    handleFirestoreError(err, OperationType.DELETE, `${colName}/${docId}`);
  }
}

export async function savePreferences(prefs) {
  const user = await ensureSignedIn();
  const path = `preferences/${user.uid}`;
  try {
    await setDoc(
      doc(db, "preferences", user.uid),
      {
        ownerId: user.uid,
        lowPerf: Boolean(prefs.lowPerf),
        staticMode: Boolean(prefs.staticMode),
        intensity: Number(prefs.intensity ?? 1.0),
        teachingMode: Boolean(prefs.teachingMode),
        autoSpeak: Boolean(prefs.autoSpeak),
        language: prefs.language || "en",
        voiceProfile: prefs.voiceProfile || "professional",
        voiceRate: Number(prefs.voiceRate ?? 1.0),
        voiceVolume: Number(prefs.voiceVolume ?? 0.92),
        voiceMuted: Boolean(prefs.voiceMuted),
        voiceName: String(prefs.voiceName || "").slice(0, 120),
        geminiModel: String(prefs.geminiModel || "gemini-2.5-flash").slice(0, 80),
        emergencyStop: Boolean(prefs.emergencyStop),
        updatedAt: serverTimestamp(),
      },
      { merge: false }
    );
  } catch (err) {
    handleFirestoreError(err, OperationType.WRITE, path);
  }
}

export async function clearOwnerConversations(uid, conversations, messages) {
  await ensureSignedIn();
  const batch = writeBatch(db);
  for (const m of messages) {
    if (m.ownerId === uid) batch.delete(doc(db, "messages", m.id));
  }
  for (const c of conversations) {
    if (c.ownerId === uid) batch.delete(doc(db, "conversations", c.id));
  }
  try {
    await batch.commit();
  } catch (err) {
    handleFirestoreError(err, OperationType.DELETE, "conversations");
  }
}
