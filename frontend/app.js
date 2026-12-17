/* VidsSave clone frontend — mirrors the original page's flows:
   empty-alert popover, paste-to-parse, cache+source parse merge, loading/error/result
   states, keyword search, Show More, direct (Fast) downloads and the
   "Preparing your video" download/create popup with progress polling. */
"use strict";

/* ---------------- i18n (core strings; en is the reference from the original) ---------------- */
const I18N = {
  en: {
    download: "Download", video: "Video", audio: "Music", picture: "Image",
    show_more: "Show More", show_less: "Show Less", no_data: "No Data", fast: "Fast",
    enter_url: "Please enter the URL", loading: "Loading...",
    loading_progress_checking: "Checking link validity...",
    loading_progress_fetching: "Fetching available resolutions...",
    loading_progress_ready: "Almost ready!",
    get_resource_failed: "get resource failed", video_parsing_failed: "Video parsing failed",
    try_again: "Please try again",
    channel_download_tips: "Link of channel is not supported for download",
    live_download_tips: "Live video downloads are not supported",
    errors: {
      invalid_url: "Invalid link. Please copy and paste the full link and try again.",
      private_account: "This page is private and cannot be downloaded.",
      private_content: "This content is from a private account and cannot be downloaded.",
      content_not_found: "Link not found. This content is no longer available or may have been removed.",
      rate_limited: "Too many requests. Please try again later.",
      timeout: "Request timed out. Please try again.",
      reddit_auth_required: "Reddit requires authentication for this post. The server owner can configure Reddit API credentials or a cookies file (see README).",
      facebook_auth_required: "This Facebook post is not accessible without login. The server owner can configure Facebook cookies (see README).",
      unknown: "Something went wrong. Please try again later."
    },
    dl_title: "Preparing your video — just a moment",
    dl_title_music: "Preparing your audio — just a moment",
    dl_do_not_close: "Please do not close this page until the download starts",
    dl_ready: "Your video is ready for downloading!",
    dl_ready_music: "Your audio is ready for downloading!",
    dl_download: "Download Now", dl_fail: "Download Failed!", dl_retry: "Retry",
    dl_other: "Other resolutions",
    fast_link_tips: "Click here to download {quality} video without waiting",
    fast_link_tips_music: "Click here to download {quality} audio without waiting",
    fb_title: "Feedback", fb_email: "Please enter your email", fb_content: "Please enter your opinion",
    fb_success: "Thank you for your feedback!", fb_oversize: "The image size cannot exceed 5MB!",
    platform_only: "This clone implements the YouTube downloader only."
  },
  es: {
    download: "Descargar", video: "Video", audio: "Música", picture: "Imagen",
    show_more: "Mostrar más", show_less: "Mostrar menos", no_data: "Sin datos", fast: "Rápido",
    enter_url: "Por favor ingresa la URL", loading: "Cargando...",
    loading_progress_checking: "Comprobando el enlace...",
    loading_progress_fetching: "Obteniendo resoluciones disponibles...",
    loading_progress_ready: "¡Casi listo!",
    get_resource_failed: "error al obtener el recurso", video_parsing_failed: "Error al analizar el video",
    try_again: "Inténtalo de nuevo",
    channel_download_tips: "Los enlaces de canales no son compatibles",
    live_download_tips: "Las transmisiones en vivo no son compatibles",
    errors: {
      invalid_url: "Enlace no válido. Copia y pega el enlace completo e inténtalo de nuevo.",
      private_account: "Esta página es privada y no se puede descargar.",
      private_content: "Este contenido es de una cuenta privada y no se puede descargar.",
      content_not_found: "Enlace no encontrado. Este contenido ya no está disponible o fue eliminado.",
      rate_limited: "Demasiadas solicitudes. Inténtalo de nuevo más tarde.",
      timeout: "La solicitud agotó el tiempo. Inténtalo de nuevo.",
      unknown: "Algo salió mal. Inténtalo de nuevo más tarde."
    },
    dl_title: "Preparando tu video — un momento", dl_title_music: "Preparando tu audio — un momento",
    dl_do_not_close: "No cierres esta página hasta que comience la descarga",
    dl_ready: "¡Tu video está listo para descargar!", dl_ready_music: "¡Tu audio está listo para descargar!",
    dl_download: "Descargar ahora", dl_fail: "¡Descarga fallida!", dl_retry: "Reintentar", dl_other: "Otras resoluciones",
    fast_link_tips: "Haz clic aquí para descargar el video {quality} sin esperar",
    fast_link_tips_music: "Haz clic aquí para descargar el audio {quality} sin esperar",
    fb_title: "Comentarios", fb_email: "Ingresa tu correo", fb_content: "Ingresa tu opinión",
    fb_success: "¡Gracias por tus comentarios!", fb_oversize: "¡La imagen no puede superar los 5MB!",
    platform_only: "Este clon solo implementa el descargador de YouTube."
  },
  fr: {
    download: "Télécharger", video: "Vidéo", audio: "Musique", picture: "Image",
    show_more: "Afficher plus", show_less: "Afficher moins", no_data: "Aucune donnée", fast: "Rapide",
    enter_url: "Veuillez saisir l'URL", loading: "Chargement...",
    loading_progress_checking: "Vérification du lien...", loading_progress_fetching: "Récupération des résolutions...",
    loading_progress_ready: "Presque prêt !",
    get_resource_failed: "échec de récupération", video_parsing_failed: "Échec de l'analyse vidéo", try_again: "Réessayer",
    channel_download_tips: "Les liens de chaînes ne sont pas pris en charge",
    live_download_tips: "Les directs ne sont pas pris en charge",
    errors: { invalid_url: "Lien invalide. Copiez le lien complet et réessayez.", private_account: "Cette page est privée et ne peut pas être téléchargée.", private_content: "Ce contenu provient d'un compte privé.", content_not_found: "Lien introuvable. Ce contenu n'est plus disponible.", rate_limited: "Trop de requêtes. Réessayez plus tard.", timeout: "Délai dépassé. Réessayez.", unknown: "Une erreur est survenue. Réessayez plus tard." },
    dl_title: "Préparation de votre vidéo — un instant", dl_title_music: "Préparation de votre audio — un instant",
    dl_do_not_close: "Ne fermez pas cette page avant le début du téléchargement",
    dl_ready: "Votre vidéo est prête !", dl_ready_music: "Votre audio est prêt !",
    dl_download: "Télécharger", dl_fail: "Échec du téléchargement !", dl_retry: "Réessayer", dl_other: "Autres résolutions",
    fast_link_tips: "Cliquez ici pour télécharger la vidéo {quality} sans attendre",
    fast_link_tips_music: "Cliquez ici pour télécharger l'audio {quality} sans attendre",
    fb_title: "Commentaire", fb_email: "Entrez votre e-mail", fb_content: "Entrez votre avis",
    fb_success: "Merci pour votre retour !", fb_oversize: "L'image ne doit pas dépasser 5 Mo !",
    platform_only: "Ce clone implémente uniquement le téléchargeur YouTube."
  },
  de: {
    download: "Herunterladen", video: "Video", audio: "Musik", picture: "Bild",
    show_more: "Mehr anzeigen", show_less: "Weniger anzeigen", no_data: "Keine Daten", fast: "Schnell",
    enter_url: "Bitte URL eingeben", loading: "Laden...",
    loading_progress_checking: "Link wird geprüft...", loading_progress_fetching: "Auflösungen werden abgerufen...",
    loading_progress_ready: "Fast fertig!",
    get_resource_failed: "Ressource fehlgeschlagen", video_parsing_failed: "Videoanalyse fehlgeschlagen", try_again: "Erneut versuchen",
    channel_download_tips: "Kanallinks werden nicht unterstützt",
    live_download_tips: "Live-Videos werden nicht unterstützt",
    errors: { invalid_url: "Ungültiger Link. Bitte kopieren Sie den vollständigen Link.", private_account: "Diese Seite ist privat.", private_content: "Dieser Inhalt stammt von einem privaten Konto.", content_not_found: "Link nicht gefunden. Inhalt nicht mehr verfügbar.", rate_limited: "Zu viele Anfragen. Bitte später erneut versuchen.", timeout: "Zeitüberschreitung. Bitte erneut versuchen.", unknown: "Etwas ist schiefgelaufen. Bitte später erneut versuchen." },
    dl_title: "Ihr Video wird vorbereitet — einen Moment", dl_title_music: "Ihr Audio wird vorbereitet — einen Moment",
    dl_do_not_close: "Bitte schließen Sie diese Seite nicht, bis der Download beginnt",
    dl_ready: "Ihr Video ist bereit!", dl_ready_music: "Ihr Audio ist bereit!",
    dl_download: "Jetzt herunterladen", dl_fail: "Download fehlgeschlagen!", dl_retry: "Erneut versuchen", dl_other: "Andere Auflösungen",
    fast_link_tips: "Klicken Sie hier, um das {quality}-Video ohne Warten herunterzuladen",
    fast_link_tips_music: "Klicken Sie hier, um das {quality}-Audio ohne Warten herunterzuladen",
    fb_title: "Feedback", fb_email: "Bitte E-Mail eingeben", fb_content: "Bitte Ihre Meinung eingeben",
    fb_success: "Vielen Dank für Ihr Feedback!", fb_oversize: "Das Bild darf 5 MB nicht überschreiten!",
    platform_only: "Dieser Klon implementiert nur den YouTube-Downloader."
  },
  pt: {
    download: "Baixar", video: "Vídeo", audio: "Música", picture: "Imagem",
    show_more: "Mostrar mais", show_less: "Mostrar menos", no_data: "Sem dados", fast: "Rápido",
    enter_url: "Por favor, insira o URL", loading: "Carregando...",
    loading_progress_checking: "Verificando o link...", loading_progress_fetching: "Buscando resoluções disponíveis...",
    loading_progress_ready: "Quase pronto!",
    get_resource_failed: "falha ao obter recurso", video_parsing_failed: "Falha ao analisar o vídeo", try_again: "Tentar novamente",
    channel_download_tips: "Links de canais não são suportados",
    live_download_tips: "Transmissões ao vivo não são suportadas",
    errors: { invalid_url: "Link inválido. Copie o link completo e tente novamente.", private_account: "Esta página é privada.", private_content: "Este conteúdo é de uma conta privada.", content_not_found: "Link não encontrado. Conteúdo indisponível.", rate_limited: "Muitas solicitações. Tente mais tarde.", timeout: "Tempo esgotado. Tente novamente.", unknown: "Algo deu errado. Tente mais tarde." },
    dl_title: "Preparando seu vídeo — um momento", dl_title_music: "Preparando seu áudio — um momento",
    dl_do_not_close: "Não feche esta página até o download começar",
    dl_ready: "Seu vídeo está pronto!", dl_ready_music: "Seu áudio está pronto!",
    dl_download: "Baixar agora", dl_fail: "Falha no download!", dl_retry: "Tentar novamente", dl_other: "Outras resoluções",
    fast_link_tips: "Clique aqui para baixar o vídeo {quality} sem esperar",
    fast_link_tips_music: "Clique aqui para baixar o áudio {quality} sem esperar",
    fb_title: "Feedback", fb_email: "Insira seu e-mail", fb_content: "Insira sua opinião",
    fb_success: "Obrigado pelo feedback!", fb_oversize: "A imagem não pode exceder 5MB!",
    platform_only: "Este clone implementa apenas o downloader do YouTube."
  },
  it: {
    download: "Scarica", video: "Video", audio: "Musica", picture: "Immagine",
    show_more: "Mostra altro", show_less: "Mostra meno", no_data: "Nessun dato", fast: "Veloce",
    enter_url: "Inserisci l'URL", loading: "Caricamento...",
    loading_progress_checking: "Controllo del link...", loading_progress_fetching: "Recupero risoluzioni...",
    loading_progress_ready: "Quasi pronto!",
    get_resource_failed: "recupero non riuscito", video_parsing_failed: "Analisi video non riuscita", try_again: "Riprova",
    channel_download_tips: "I link dei canali non sono supportati",
    live_download_tips: "I live non sono supportati",
    errors: { invalid_url: "Link non valido. Copia il link completo e riprova.", private_account: "Questa pagina è privata.", private_content: "Contenuto da account privato.", content_not_found: "Link non trovato. Contenuto non più disponibile.", rate_limited: "Troppe richieste. Riprova più tardi.", timeout: "Timeout. Riprova.", unknown: "Qualcosa è andato storto. Riprova più tardi." },
    dl_title: "Preparazione del video — un momento", dl_title_music: "Preparazione dell'audio — un momento",
    dl_do_not_close: "Non chiudere questa pagina finché il download non inizia",
    dl_ready: "Il tuo video è pronto!", dl_ready_music: "Il tuo audio è pronto!",
    dl_download: "Scarica ora", dl_fail: "Download non riuscito!", dl_retry: "Riprova", dl_other: "Altre risoluzioni",
    fast_link_tips: "Clicca qui per scaricare il video {quality} senza attendere",
    fast_link_tips_music: "Clicca qui per scaricare l'audio {quality} senza attendere",
    fb_title: "Feedback", fb_email: "Inserisci la tua email", fb_content: "Inserisci la tua opinione",
    fb_success: "Grazie per il feedback!", fb_oversize: "L'immagine non può superare i 5MB!",
    platform_only: "Questo clone implementa solo il downloader YouTube."
  },
  id: {
    download: "Unduh", video: "Video", audio: "Musik", picture: "Gambar",
    show_more: "Tampilkan lebih banyak", show_less: "Tampilkan lebih sedikit", no_data: "Tidak ada data", fast: "Cepat",
    enter_url: "Masukkan URL", loading: "Memuat...",
    loading_progress_checking: "Memeriksa tautan...", loading_progress_fetching: "Mengambil resolusi yang tersedia...",
    loading_progress_ready: "Hampir siap!",
    get_resource_failed: "gagal mendapatkan sumber", video_parsing_failed: "Gagal mengurai video", try_again: "Coba lagi",
    channel_download_tips: "Tautan channel tidak didukung",
    live_download_tips: "Siaran langsung tidak didukung",
    errors: { invalid_url: "Tautan tidak valid. Salin tautan lengkap dan coba lagi.", private_account: "Halaman ini privat.", private_content: "Konten dari akun privat.", content_not_found: "Tautan tidak ditemukan. Konten tidak lagi tersedia.", rate_limited: "Terlalu banyak permintaan. Coba lagi nanti.", timeout: "Waktu habis. Coba lagi.", unknown: "Terjadi kesalahan. Coba lagi nanti." },
    dl_title: "Menyiapkan video Anda — sebentar", dl_title_music: "Menyiapkan audio Anda — sebentar",
    dl_do_not_close: "Jangan tutup halaman ini sampai unduhan dimulai",
    dl_ready: "Video Anda siap diunduh!", dl_ready_music: "Audio Anda siap diunduh!",
    dl_download: "Unduh sekarang", dl_fail: "Unduhan gagal!", dl_retry: "Coba lagi", dl_other: "Resolusi lain",
    fast_link_tips: "Klik di sini untuk mengunduh video {quality} tanpa menunggu",
    fast_link_tips_music: "Klik di sini untuk mengunduh audio {quality} tanpa menunggu",
    fb_title: "Masukan", fb_email: "Masukkan email Anda", fb_content: "Masukkan pendapat Anda",
    fb_success: "Terima kasih atas masukannya!", fb_oversize: "Gambar tidak boleh melebihi 5MB!",
    platform_only: "Klon ini hanya mengimplementasikan pengunduh YouTube."
  },
  hi: {
    download: "डाउनलोड", video: "वीडियो", audio: "संगीत", picture: "तस्वीर",
    show_more: "और दिखाएँ", show_less: "कम दिखाएँ", no_data: "कोई डेटा नहीं", fast: "तेज़",
    enter_url: "कृपया URL डालें", loading: "लोड हो रहा है...",
    loading_progress_checking: "लिंक की जाँच हो रही है...", loading_progress_fetching: "उपलब्ध रिज़ॉल्यूशन लाए जा रहे हैं...",
    loading_progress_ready: "लगभग तैयार है!",
    get_resource_failed: "संसाधन प्राप्त करने में विफल", video_parsing_failed: "वीडियो विश्लेषण विफल", try_again: "पुनः प्रयास करें",
    channel_download_tips: "चैनल लिंक समर्थित नहीं हैं",
    live_download_tips: "लाइव वीडियो समर्थित नहीं हैं",
    errors: { invalid_url: "अमान्य लिंक। कृपया पूरा लिंक कॉपी करके फिर प्रयास करें।", private_account: "यह पृष्ठ निजी है।", private_content: "यह सामग्री निजी खाते की है।", content_not_found: "लिंक नहीं मिला। सामग्री उपलब्ध नहीं है।", rate_limited: "बहुत अधिक अनुरोध। बाद में प्रयास करें।", timeout: "समय समाप्त। पुनः प्रयास करें।", unknown: "कुछ गलत हो गया। बाद में प्रयास करें।" },
    dl_title: "आपका वीडियो तैयार हो रहा है — थोड़ी प्रतीक्षा करें", dl_title_music: "आपका ऑडियो तैयार हो रहा है — थोड़ी प्रतीक्षा करें",
    dl_do_not_close: "डाउनलोड शुरू होने तक यह पृष्ठ बंद न करें",
    dl_ready: "आपका वीडियो डाउनलोड के लिए तैयार है!", dl_ready_music: "आपका ऑडियो डाउनलोड के लिए तैयार है!",
    dl_download: "अभी डाउनलोड करें", dl_fail: "डाउनलोड विफल!", dl_retry: "पुनः प्रयास", dl_other: "अन्य रिज़ॉल्यूशन",
    fast_link_tips: "{quality} वीडियो बिना प्रतीक्षा डाउनलोड करने के लिए यहाँ क्लिक करें",
    fast_link_tips_music: "{quality} ऑडियो बिना प्रतीक्षा डाउनलोड करने के लिए यहाँ क्लिक करें",
    fb_title: "प्रतिक्रिया", fb_email: "अपना ईमेल डालें", fb_content: "अपनी राय डालें",
    fb_success: "आपकी प्रतिक्रिया के लिए धन्यवाद!", fb_oversize: "तस्वीर 5MB से अधिक नहीं हो सकती!",
    platform_only: "यह क्लोन केवल YouTube डाउनलोडर लागू करता है।"
  }
};
let LANG = "en";
const t = (k) => (I18N[LANG] && I18N[LANG][k]) || I18N.en[k] || k;
const terr = (code) => (I18N[LANG]?.errors?.[code]) || I18N.en.errors[code] || I18N.en.errors.unknown;

const LANGS = [
  ["English", "en"], ["Español", "es"], ["العربية", "ar"], ["Português", "pt"],
  ["Indonesia", "id"], ["Français", "fr"], ["日本語", "ja"], ["Русский", "ru"],
  ["Deutsch", "de"], ["한국어", "ko"], ["Tiếng Việt", "vi"], ["Italiano", "it"],
  ["Türkçe", "tr"], ["বাংলা", "bn"], ["தமிழ்", "ta"], ["ਪੰਜਾਬੀ", "pa"],
  ["اُردُو", "ur"], ["తెలుగు", "te"], ["हिंदी", "hi"], ["Malaysia", "ms"],
  ["ภาษาไทย", "th"], ["မြန်မာဘာသာ", "my"]
];

/* ---------------- platforms ---------------- */
const ICONS = {
  play: '<svg viewBox="0 0 24 24"><rect x="2" y="5" width="20" height="14" rx="4" fill="#ff0033"/><path d="M10 9.5l5 2.5-5 2.5z" fill="#fff"/></svg>',
  camera: '<svg viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="5" fill="none" stroke="#c13584" stroke-width="2"/><circle cx="12" cy="12" r="4" fill="none" stroke="#c13584" stroke-width="2"/><circle cx="17.2" cy="6.8" r="1.3" fill="#c13584"/></svg>',
  fb: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" fill="#1877f2"/><path d="M14.5 21v-7h2.6l.4-3h-3V9.1c0-.9.3-1.5 1.6-1.5h1.5V4.9c-.3 0-1.2-.1-2.3-.1-2.3 0-3.9 1.4-3.9 4v2.2H8.8v3h2.6v7z" fill="#fff"/></svg>',
  tt: '<svg viewBox="0 0 24 24"><path d="M16.6 3c.4 2.1 1.8 3.6 3.9 3.9v3c-1.5 0-2.9-.5-3.9-1.3v6.6c0 3.3-2.5 5.8-5.8 5.8A5.8 5.8 0 1 1 15 15.2v3.1a2.7 2.7 0 1 1-2.7-2.7c.3 0 .6 0 .9.1V3z" fill="#111"/></svg>',
  pin: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" fill="#e60023"/><path d="M12 5a5.2 5.2 0 0 0-4.9 6.9c.2.5.5.9.8 1.2l.4-1.5s-.1-.4-.1-.6c0-1 .6-1.7 1.4-1.7.7 0 1.1.5 1.1 1.2 0 .7-.5 1.8-.7 2.8-.1.8.4 1.5 1.2 1.5 1.5 0 2.6-1.6 2.6-3.8 0-2-1.4-3.4-3.5-3.4-2.4 0-3.8 1.8-3.8 3.6 0 .7.3 1.5.6 1.9.1.1.1.2.1.3l-.3 1c0 .2.1.2.3.1 1-.4 1.9-1.5 2.3-2.9.1-.5.6-2.6.6-2.6s-.2-.4-.2-1c0-.9.5-1.6 1.2-1.6.6 0 1 .4 1 1 0 .6-.4 1.5-.6 2.3-.2.7.4 1.3 1.1 1.3 1.3 0 2.3-1.4 2.3-3.4C15.9 7 14.3 5 12 5z" fill="#fff" transform="scale(.92) translate(1 1)"/></svg>',
  reddit: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" fill="#ff4500"/><circle cx="8.6" cy="11" r="1.4" fill="#fff"/><circle cx="15.4" cy="11" r="1.4" fill="#fff"/><path d="M8 15.5c1.1 1 2.5 1.5 4 1.5s2.9-.5 4-1.5" fill="none" stroke="#fff" stroke-width="1.6" stroke-linecap="round"/><path d="M12 8l1.2-2.8 3 .6" fill="none" stroke="#fff" stroke-width="1.4"/><circle cx="16.6" cy="6.4" r="1.1" fill="#fff"/></svg>',
  threads: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" fill="#111"/><path d="M12 7.2c2.7 0 4.9 1.9 5.3 4.6.5 3-1.4 5.1-3.9 5.1-1.3 0-2.3-.6-2.8-1.5-.4-.8-.3-1.8.3-2.4.7-.7 1.9-.7 2.5.1.3.4.4.9.3 1.4-.1.7-.9 1.1-1.6 1 .3.8 1.1 1.3 2 1.2 1.6-.2 2.7-1.8 2.4-4.1-.3-2.4-2-4-4.4-4-2.8 0-4.8 2-4.8 4.9 0 2.7 1.8 4.7 4.4 5" fill="none" stroke="#fff" stroke-width="1.7" stroke-linecap="round"/></svg>',
  dm: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" fill="#25c3a9"/><path d="M8 8.5v7l6-3.5z" fill="#fff"/></svg>',
  home: '<svg viewBox="0 0 24 24"><path d="M4 11l8-7 8 7v9h-6v-6h-4v6H4z" fill="#00c246"/></svg>'
};
const NAV = [
  ["Home", "/index-3tz", "home", ""],
  ["YouTube", "/youtube-video-downloader-8hs", "play", "yt"],
  ["Instagram", "/ins", "camera", "ins"],
  ["Facebook", "/facebook", "fb", "fb"],
  ["TikTok", "/tiktok", "tt", "tiktok"],
  ["Pinterest", "/pin-3bx", "pin", "pin"],
  ["Reddit", "/reddit", "reddit", "reddit"],
  ["Threads", "/threads", "threads", "threads"],
  ["Dailymotion", "/dailymotion-1mf", "dm", "dm"]
];
const PLATFORM_CARDS = [
  ["YouTube Downloader", "Download YouTube videos in HD, Full HD, or MP3 format", "play", "/youtube-video-downloader-8hs", "#ff0033"],
  ["Facebook Downloader", "Download Facebook videos, reels, and stories in MP4", "fb", "/facebook", "#1877f2"],
  ["TikTok Downloader", "Download TikTok videos without watermark in HD", "tt", "/tiktok", "#111111"],
  ["Instagram Downloader", "Save Instagram videos, reels, and stories instantly", "camera", "/ins", "#c13584"],
  ["Pinterest Downloader", "Download Pinterest videos, images, and GIFs", "pin", "/pin-3bx", "#e60023"],
  ["Reddit Downloader", "Download Reddit videos with audio merged into one MP4", "reddit", "/reddit", "#ff4500"],
  ["Threads Downloader", "Download public Threads videos as MP4", "threads", "/threads", "#111111"],
  ["Dailymotion Downloader", "Download Dailymotion videos in HD MP4", "dm", "/dailymotion-1mf", "#25c3a9"]
];
const KIND_META = {
  yt: { title: "YouTube Video Downloader", sub: "Download YouTube Videos Online Free", ph: "Paste YouTube video link", crumb: "YouTube Video Downloader", pageTitle: "Free YouTube Video Downloader - Download YouTube Videos HD" },
  ins: { title: "Instagram Video Downloader", sub: "Save Videos from Instagram in HD", ph: "Paste Instagram post/reel link (e.g., https://instagram.com/p/xxxx)", crumb: "Instagram Video Downloader", pageTitle: "Free Instagram Video Downloader - Download Instagram Videos HD" },
  fb: { title: "Facebook Video Downloader", sub: "Download Facebook Reels, Stories & Videos in HD MP4", ph: "Paste Facebook video link (e.g., https://facebook.com/watch/?v=xxxx)", crumb: "Facebook Video Downloader", pageTitle: "Video Downloader Facebook for Free | VidsSave" },
  tiktok: { title: "TikTok Video Downloader", sub: "Download TikTok videos without watermark, free and easy", ph: "Paste TikTok video link (e.g., https://tiktok.com/@user/video/xxxx)", crumb: "TikTok Video Downloader", pageTitle: "Free TikTok Video Downloader - Download TikTok Videos HD" },
  pin: { title: "Pinterest Video Downloader Online (MP4 & Images)", sub: "Download Pinterest videos, images & GIFs - Quick & Free", ph: "Paste Pinterest video/image link (e.g., https://pinterest.com/pin/xxxx)", crumb: "Pinterest Video Downloader", pageTitle: "Free Pinterest Video Downloader - Download Pinterest Videos & Images" },
  reddit: { title: "Reddit Video Downloader with Audio", sub: "Download Reddit videos with sound merged into one MP4", ph: "Paste Reddit post link (e.g., https://reddit.com/r/xxx/comments/xxx)", crumb: "Reddit", pageTitle: "Reddit Video Downloader with Audio – Save Reddit Videos as MP4" },
  threads: { title: "Threads Video Downloader", sub: "Download any public Threads video in HD as an MP4 file", ph: "Paste Threads post link (e.g., https://www.threads.net/@username/post/xxx)", crumb: "Threads Video Downloader", pageTitle: "Free Threads Video Downloader - Download Threads Videos HD" },
  dm: { title: "Dailymotion Video Downloader", sub: "Download Dailymotion videos in HD MP4, fast, free, no watermark", ph: "Paste Dailymotion video link (e.g., https://www.dailymotion.com/video/xxxxxx)", crumb: "Dailymotion Video Downloader", pageTitle: "Free Dailymotion Video Downloader - Download Dailymotion Videos HD" }
};
const FOOTER_COLS = [
  ["Video Downloaders", [["YouTube to MP4", "/"], ["YouTube to MP3", "/"], ["YouTube Music Downloader", "/"], ["YouTube Movies Downloader", "/"]]],
  ["YouTube Guides", [["Why Can't I Download YouTube Videos?", "#faq"], ["How to Download YouTube Shorts", "#how-to"], ["How to Extract Audio from YouTube Video", "#faq"], ["Why Is There No Sound After Downloading YouTube Video?", "#faq"], ["About YouTube Video Downloader", "#what"]]],
  ["Supported Platforms", [["Instagram Downloader", "/ins"], ["Instagram Video Download", "/ins/video"], ["Instagram Reels Download", "/ins/reels"], ["Instagram Story Downloader", "/ins/story"], ["TikTok Video Downloader", "/tiktok"], ["Reddit Video Downloader", "/reddit"], ["Threads Video Downloader", "/threads"], ["Dailymotion Video Downloader", "/dailymotion-1mf"], ["YouTube Video Downloader Pakistan", "/youtube-video-downloader-8hs"], ["YouTube Video Downloader Bangladesh", "/youtube-video-downloader-8hs"]]],
  ["Instagram Guides", [["How to Download Instagram Photos in HD", "#guide"]]],
  ["Pinterest Guides", [["Why Is Pinterest Not Letting Me Download?", "#guide"], ["Pinterest GIF Downloader", "#guide"]]],
  ["TikTok Guides", [["How to Download TikTok Sounds", "#guide"]]],
  ["Topic", [["Hot Topic", "#platforms"]]],
  ["Policy", [["Privacy Policy", "#privacy"], ["Terms of Service", "#terms"]]],
  ["Contact", [["About Us", "#what"]]],
  ["Browser Extension", [["Introduction", "#fastest"], ["Chrome Extension", "#fastest"]]]
];
const FAQ_ITEMS = [
  ["Is VidsSave free to use?", "Yes, it’s 100% free. Download as many videos as you like. No signups, no hidden fees."],
  ["Can I extract audio only?", "Absolutely. Convert any video to MP3 in seconds, with just a few clicks."],
  ["Is there a download limit?", "No limits. Use VidsSave as much as you need."],
  ["Is it safe and private?", "Yes. We never store your data. All downloads are secure and anonymous."],
  ["Does it work on mobile and desktop?", "Yes! VidsSave is fully responsive. Works great on phones, tablets, and computers."]
];

/* ---------------- helpers ---------------- */
const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];
function toast(msg, kind = "") {
  const el = document.createElement("div");
  el.className = "toast " + kind;
  el.textContent = msg;
  $("#toast-region").appendChild(el);
  setTimeout(() => el.remove(), 3800);
}
const fmtSize = (n) => {
  n = Number(n) || 0;
  if (n >= 1e9) return (n / 1e9).toFixed(2) + " GB";
  if (n >= 1e6) return (n / 1e6).toFixed(2) + " MB";
  if (n >= 1e3) return (n / 1e3).toFixed(2) + " KB";
  return n + " B";
};
function fmtDuration(sec) {
  sec = Math.round(Number(sec) || 0);
  const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
  const p2 = (x) => String(x).padStart(2, "0");
  return h > 0 ? `${h}:${p2(m)}:${p2(s)}` : `${p2(m)}:${p2(s)}`;
}
const youtubeId = (url) => {
  const m = String(url || "").match(/(?:v=|youtu\.be\/|shorts\/|live\/|embed\/)([A-Za-z0-9_-]{11})/);
  return m ? m[1] : null;
};
const isYouTubeUrl = (s) => /^(https?:\/\/)?(www\.)?(youtube\.com|youtu\.be)\/.+$/.test(s);
function extractUrl(s) {
  const m = String(s || "").match(/https?:\/\/[^\s"'<>]+/);
  return m ? m[0] : (s || "").trim();
}

/* ---------------- routing / kind ---------------- */
function detectKind() {
  const p = location.pathname;
  const qs = new URLSearchParams(location.search);
  if (p.startsWith("/ins")) return "ins";
  if (p.startsWith("/facebook")) return "fb";
  if (p.startsWith("/tiktok")) return "tiktok";
  if (p.startsWith("/pin")) return "pin";
  if (p.startsWith("/reddit")) return "reddit";
  if (p.startsWith("/threads")) return "threads";
  if (p.startsWith("/dailymotion")) return "dm";
  return "yt";
}
let KIND = detectKind();

const REDDIT_FAQ_ITEMS = [
  ["What is a Reddit video downloader?", "A Reddit video downloader is an online tool that saves public Reddit videos as MP4 files. VidsSave also merges separate video and audio tracks so your download includes sound."],
  ["How do I use VidsSave as a Reddit video downloader?", "Copy the Reddit post link, paste it into VidsSave.com, click Download, then choose the quality you want. The Reddit video will be saved as an MP4 file."],
  ["Can this Reddit video downloader save videos with audio?", "Yes. Reddit often stores video and audio separately, and VidsSave merges both tracks automatically into one MP4 file with sound."],
  ["Does the Reddit video downloader work on iPhone and Android?", "Yes. Open VidsSave.com in your mobile browser, paste the public Reddit link, and download the MP4 directly to your phone or tablet."],
  ["Do I need a Reddit account to download Reddit videos?", "No. You only need a public Reddit post link. VidsSave does not require login, cookies, or access to your Reddit account."]
];

const FB_FAQ_ITEMS = [
  ["Can I download Facebook Stories or Live videos?", "Yes — as long as the Story is public or saved as a highlight. Live videos can only be downloaded if they’re available as replays."],
  ["Do I need to log in to download videos?", "No. You can download Facebook video using just the video link — no account or app required."],
  ["What video quality is supported?", "You can download Facebook video in its original quality — from SD up to HD (1080p), based on what was uploaded."],
  ["Is this really free to use?", "Yes! This online facebook video downloader is completely free. No subscriptions, no hidden costs."],
  ["Can I download multiple videos at once?", "Not yet. For now, videos must be downloaded one by one. Bulk support may come in future updates."]
];

function renderFaq(items) {
  $("#faq-list").innerHTML = items.map(([q, a]) =>
    `<div class="faq-item"><button type="button" class="faq-q" aria-expanded="false"><span>${q}</span><span class="arrow">▾</span></button><div class="faq-a" hidden>${a}</div></div>`).join("");
  $$(".faq-q").forEach((btn) => btn.addEventListener("click", () => {
    const item = btn.parentElement;
    const open = item.classList.toggle("open");
    btn.setAttribute("aria-expanded", String(open));
    item.querySelector(".faq-a").hidden = !open;
  }));
}

function applyKind() {
  const meta = KIND_META[KIND] || KIND_META.yt;
  document.title = meta.pageTitle;
  $("#hero-h1").textContent = meta.title;
  $("#hero-h2").textContent = meta.sub;
  $("#crumb-current").textContent = meta.crumb;
  const input = $("#url-input-wrapper");
  input.placeholder = meta.ph;
  input.setAttribute("aria-label", meta.ph);
  $$("#main-nav a").forEach((a) => a.classList.toggle("active", a.dataset.kind === KIND));
  $("#trick-url").textContent = `${location.origin}/watch?v=dQw4w9WgXcQ`;
  if (KIND === "reddit") {
    // Reddit page sections (verbatim from vidssave.com/reddit)
    $("#guide").hidden = true;
    $("#fastest").hidden = true;
    $("#how-to").innerHTML = `
      <h2>How to Use</h2>
      <h3 class="sub-h">Steps to Download from Mobile App</h3>
      <div class="steps-row three">
        <div class="step-card"><div class="step-num">Step 1:</div><p>Open the Reddit app and find the post with the video you want to save. Tap the Share button below the post.</p></div>
        <div class="step-card"><div class="step-num">Step 2:</div><p>Select 'Copy Link' to copy the Reddit post URL to your clipboard.</p></div>
        <div class="step-card"><div class="step-num">Step 3:</div><p>Go to VidsSave.com, paste the copied link, and our tool will merge the video and audio into one MP4. Click 'Download' to save it.</p></div>
      </div>
      <h3 class="sub-h">Steps to Download from Desktop</h3>
      <div class="steps-row three">
        <div class="step-card"><div class="step-num">Step 1:</div><p>On reddit.com, find the post with the video you want to download. Click 'Share' below the post.</p></div>
        <div class="step-card"><div class="step-num">Step 2:</div><p>Select 'Copy link' to copy the post URL.</p></div>
        <div class="step-card"><div class="step-num">Step 3:</div><p>Go to VidsSave.com, paste the copied link, wait for the video to be analyzed and merged with audio, then hit Download.</p></div>
      </div>`;
    $("#what").innerHTML = `
      <h2>What You Can Download with VidsSave Reddit Downloader</h2>
      <div class="cards-grid three">
        <div class="info-card"><div class="info-icon">🎬</div><h3>Videos with Audio</h3><p>Reddit stores video and audio separately. VidsSave merges them automatically so you always get sound.</p></div>
        <div class="info-card"><div class="info-icon">🖼️</div><h3>Images &amp; Galleries</h3><p>Save image posts and every picture in a gallery post at full resolution.</p></div>
        <div class="info-card"><div class="info-icon">🎵</div><h3>Audio Only</h3><p>Extract the separate audio track from a video post as MP3.</p></div>
      </div>`;
    renderFaq(REDDIT_FAQ_ITEMS);
  } else if (KIND === "fb") {
    // Facebook page sections (verbatim from vidssave.com/facebook)
    $("#guide").hidden = true;
    $("#fastest").hidden = true;
    $("#how-to").innerHTML = `
      <h2>How to Use</h2>
      <h3 class="sub-h">Steps to Download from Mobile App</h3>
      <div class="steps-row three">
        <div class="step-card"><div class="step-num">Step 1:</div><p>Open Facebook mobile and find the video. Tap Share in the bottom right.</p></div>
        <div class="step-card"><div class="step-num">Step 2:</div><p>Choose Copy Link to copy the video's URL.</p></div>
        <div class="step-card"><div class="step-num">Step 3:</div><p>Go to VidsSave.com, paste the copied link, and allow our tool to analyze it. Once processed, click 'Download' to save your video</p></div>
      </div>
      <h3 class="sub-h">Steps to Download from Desktop</h3>
      <div class="steps-row three">
        <div class="step-card"><div class="step-num">Step 1:</div><p>On facebook.com, find the video and click Share at the bottom right.</p></div>
        <div class="step-card"><div class="step-num">Step 2:</div><p>Select Copy link.</p></div>
        <div class="step-card"><div class="step-num">Step 3:</div><p>Go to VidsSave.com, paste the copied link, wait for the video to be analyzed, and hit Download.</p></div>
      </div>`;
    if (!document.querySelector("#why-choose")) {
      const why = document.createElement("section");
      why.className = "section";
      why.id = "why-choose";
      why.innerHTML = `
        <h2>Why Choose VidsSave for Facebook Video Downloads?</h2>
        <p class="section-sub">Save public Facebook videos and Reels with VidsSave. Paste a link, choose an available download option, and save the video directly from your browser.</p>
        <div class="cards-grid three">
          <div class="info-card"><div class="info-icon">⚡</div><h3>Quick Downloads</h3><p>Go from a Facebook link to download options in a few simple steps. Download speed depends on your connection and the video size.</p></div>
          <div class="info-card"><div class="info-icon">🎞️</div><h3>High Quality</h3><p>Choose from the video qualities available for your Facebook link, including HD when supported. Resolution depends on the source video.</p></div>
          <div class="info-card"><div class="info-icon">📱</div><h3>Mobile &amp; Desktop</h3><p>Use VidsSave in your browser on a phone, tablet, or computer. Save Facebook videos to the device you use every day.</p></div>
          <div class="info-card"><div class="info-icon">🔓</div><h3>No Login Required</h3><p>Download public Facebook videos without signing in to VidsSave. You do not need to provide your Facebook username or password.</p></div>
          <div class="info-card"><div class="info-icon">🧩</div><h3>No App Needed</h3><p>Download Facebook videos directly from your browser without installing extra software or a browser extension.</p></div>
          <div class="info-card"><div class="info-icon">✨</div><h3>Easy to Use</h3><p>Copy the Facebook video link, paste it into VidsSave, and click Download. Then choose an available option to save your video.</p></div>
        </div>`;
      $("#what").before(why);
    }
    $("#what").innerHTML = `
      <h2>What You Can Download with VidsSave Facebook Downloader</h2>
      <div class="cards-grid three">
        <div class="info-card"><div class="info-icon">🎬</div><h3>Feed Videos</h3><p>Save videos from timeline, groups, or public pages in MP4 format.</p></div>
        <div class="info-card"><div class="info-icon">🚫</div><h3>No watermark</h3><p>Download Facebook videos without watermark when supported.</p></div>
        <div class="info-card"><div class="info-icon">🌀</div><h3>Reels &amp; Stories</h3><p>Save public Reels and saved Story highlights in MP4.</p></div>
      </div>`;
    renderFaq(FB_FAQ_ITEMS);
  }
}

/* ---------------- static content render ---------------- */
function renderStatic() {
  $("#main-nav").innerHTML = NAV.map(([name, href, icon, kind]) =>
    `<a href="${href}" data-kind="${kind}" class="${kind === "yt" ? "active" : ""}">${ICONS[icon] || ""}<span>${name}</span></a>`).join("");
  $("#platform-cards").innerHTML = PLATFORM_CARDS.map(([name, desc, icon, href, color]) =>
    `<a class="platform-card" href="${href}"><div class="platform-icon" style="background:${color}14">${ICONS[icon]}</div><h3>${name}</h3><p>${desc}</p></a>`).join("");
  renderFaq(FAQ_ITEMS);
  $("#footer-columns").innerHTML = FOOTER_COLS.map(([h, links]) =>
    `<div class="footer-col"><h4>${h}</h4>${links.map(([n, href]) => `<a href="${href}" ${href.startsWith("#") ? "" : ""}>${n}</a>`).join("")}</div>`).join("");

  // language menu
  const menu = $("#lang-menu");
  menu.innerHTML = LANGS.map(([label, code]) => `<button type="button" data-code="${code}" data-label="${label}">${label}</button>`).join("");
  menu.addEventListener("click", (e) => {
    const b = e.target.closest("button[data-code]");
    if (!b) return;
    setLang(b.dataset.code, b.dataset.label);
    menu.hidden = true;
    $("#lang-btn").setAttribute("aria-expanded", "false");
  });
  $("#lang-btn").addEventListener("click", () => {
    const open = menu.hidden;
    menu.hidden = !open;
    $("#lang-btn").setAttribute("aria-expanded", String(open));
  });
  document.addEventListener("click", (e) => {
    if (!e.target.closest(".lang-wrap")) { menu.hidden = true; $("#lang-btn").setAttribute("aria-expanded", "false"); }
  });

  $$("[data-guide]").forEach((a) => a.addEventListener("click", (e) => {
    e.preventDefault();
    document.querySelector("#faq").scrollIntoView({ behavior: "smooth" });
  }));
  $$(".footer-col a[href^='#privacy'], .footer-col a[href^='#terms']").forEach((a) =>
    a.addEventListener("click", (e) => { e.preventDefault(); toast(a.textContent + " — placeholder in this clone"); }));
}

function setLang(code, label) {
  LANG = I18N[code] ? code : "en";
  document.documentElement.lang = code;
  $("#lang-label").textContent = label || code;
  $$("#lang-menu button").forEach((b) => b.classList.toggle("sel", b.dataset.code === code));
  $("#main-download-label").textContent = t("download");
  $("#empty-alert-msg").textContent = t("enter_url");
  $("#loading-text").textContent = t("loading");
  $("#dl-title").textContent = t("dl_title");
  $("#dl-ready-title") && ($("#dl-ready-title").textContent = t("dl_ready"));
  $("#dl-success-title").textContent = t("dl_ready");
  $("#dl-now-btn").textContent = t("dl_download");
  $("#fb-title").textContent = t("fb_title");
  $("#state-result") && refreshDynamicLabels();
}

function refreshDynamicLabels() {
  // re-render result groups if visible (Show More / Download / No Data labels)
  if (lastResult && !$("#state-result").hidden) renderResult(lastResult.data, { expanded: expandedGroups, keepScroll: true });
}

/* ---------------- panel state machine ---------------- */
let parseController = null;
let loadingTimer = null;
let loadingPct = 0;
let lastResult = null;      // {data, sourceResources}
let lastDirect = { video: null, audio: null };
let expandedGroups = false;
let emptyAlertCount = 0;
let currentStatusText = "";

const inputEl = $("#url-input-wrapper");

function setState(n) {
  $("#state-loading").hidden = n !== 1;
  $("#state-error").hidden = n !== 2;
  $("#state-result").hidden = n !== 3;
  if (n === 0) { $("#state-loading").hidden = true; $("#state-error").hidden = true; $("#state-result").hidden = true; }
  if (n !== 1) stopLoadingSim();
}

function startLoadingSim() {
  loadingPct = 0;
  stopLoadingSim();
  const tick = () => {
    loadingPct = Math.min(99, loadingPct + (loadingPct < 30 ? 4 : loadingPct < 70 ? 3 : 1));
    const label = loadingPct <= 30 ? t("loading_progress_checking") : loadingPct <= 70 ? t("loading_progress_fetching") : t("loading_progress_ready");
    currentStatusText = label;
    $("#loading-bar-fill").style.width = loadingPct + "%";
    $("#loading-mobile-status").textContent = label;
    $("#loading-mobile-pct").textContent = loadingPct + "%";
  };
  tick();
  loadingTimer = setInterval(tick, 220);
}
function stopLoadingSim() { if (loadingTimer) { clearInterval(loadingTimer); loadingTimer = null; } }

function showError(code) {
  setState(2);
  const label = terr(code);
  $("#error-msg").textContent = t("get_resource_failed");
  const retry = $("#error-retry");
  retry.textContent = label;
  retry.onclick = (e) => { e.preventDefault(); submit(true); };
  $("#error-retry-mobile").onclick = () => submit(true);
  $("#error-retry-mobile").textContent = t("try_again");
  document.querySelector(".error-mobile-text").textContent = t("video_parsing_failed");
}

function updateInputIcon() {
  const has = inputEl.value.trim().length > 0;
  $("#icon-globe").hidden = has;
  $("#icon-clear").hidden = !has;
}

inputEl.addEventListener("input", (e) => {
  updateInputIcon();
  hideEmptyAlert();
  if (!inputEl.value.trim()) { parseController?.abort(); setState(0); $("#search-results").hidden = true; }
});
inputEl.addEventListener("paste", () => {
  setTimeout(() => { inputEl.value = extractUrl(inputEl.value); updateInputIcon(); submit(true); }, 0);
});
inputEl.addEventListener("keydown", (e) => {
  if (e.key === "Enter") { e.preventDefault(); submit(true); }
});
$("#main-download-btn").addEventListener("click", () => submit(true));
$("#input-icon-btn").addEventListener("click", () => {
  if (!inputEl.value.trim()) return;
  parseController?.abort();
  setState(0);
  $("#search-results").hidden = true;
  inputEl.value = "";
  updateInputIcon();
  inputEl.focus();
});

function showEmptyAlert() {
  emptyAlertCount++;
  $("#empty-alert-msg").textContent = t("enter_url");
  $("#empty-alert").hidden = false;
  if (emptyAlertCount > 1) {
    // second empty submit: overlay + pointing hand, like the original
    $("#empty-alert").classList.add("emphasized");
    toast(t("enter_url"), "error");
  }
}
function hideEmptyAlert() { $("#empty-alert").hidden = true; $("#empty-alert").classList.remove("emphasized"); }
$("#empty-alert-close").addEventListener("click", hideEmptyAlert);
$("#empty-alert-link").addEventListener("click", () => {
  inputEl.value = $("#empty-alert-link").textContent.trim();
  updateInputIcon();
  hideEmptyAlert();
  submit(true);
});

/* ---------------- API calls ---------------- */
async function apiParse(link, origin, signal) {
  const res = await fetch("/api/parse/link", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ link, origin }), signal
  });
  return res.json();
}
async function apiSearch(keyword) {
  const res = await fetch("/api/search", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ keyword })
  });
  return res.json();
}

/* ---------------- submit / parse flow ---------------- */
let submittingAt = 0;
async function submit(fromUser) {
  hideEmptyAlert();
  const raw = inputEl.value;
  const value = extractUrl(raw).trim();
  inputEl.value = value;
  updateInputIcon();
  if (!value) { showEmptyAlert(); return; }
  if (KIND !== "yt" && KIND !== "reddit" && KIND !== "fb") { toast(t("platform_only"), "error"); return; }

  const now = Date.now();
  if (now - submittingAt < 300) return;
  submittingAt = now;

  const looksHttp = /^https?:\/\//i.test(value);
  if (!looksHttp) {
    // keyword search (hot list), as in the original
    setState(0);
    await runKeywordSearch(value);
    return;
  }
  if (KIND === "reddit") {
    const ok = /^(https?:\/\/)?([\w-]+\.)*reddit(media)?\.com\/(r|user)\/[^/]+\/comments\/[a-z0-9]+/i.test(value)
      || /^https?:\/\/redd\.it\/[a-z0-9]+/i.test(value);
    if (!ok) { showError("invalid_url"); return; }
  } else if (KIND === "fb") {
    const ok = /^https?:\/\/([\w-]+\.)*facebook\.com\//i.test(value) || /^https?:\/\/fb\.watch\//i.test(value);
    if (!ok) { showError("invalid_url"); return; }
  } else {
    if (value.includes("youtube.com") && (value.includes("/@") || /\/(channel|c)\//.test(value))) {
      toast(t("channel_download_tips"), "error");
      return;
    }
    if (!isYouTubeUrl(value)) { showError("invalid_url"); return; }
  }

  parseController?.abort();
  const ctrl = new AbortController();
  parseController = ctrl;
  expandedGroups = false;
  lastResult = null;
  setState(1);
  startLoadingSim();
  $("#search-results").hidden = true;

  // 1) cache parse (instant if previously parsed)
  let cacheData = null;
  try {
    const cached = await apiParse(value, "cache", ctrl.signal);
    if (cached.status === 1 && cached.data?.resources?.length) {
      cacheData = cached.data;
      renderResult({ ...cached.data, _fromCache: true });
    }
  } catch (e) { if (ctrl.signal.aborted) return; }

  // 2) source parse
  try {
    const res = await apiParse(value, "source", ctrl.signal);
    if (ctrl.signal.aborted) return;
    if (res.status === 1) {
      renderResult(res.data, { cacheData });
    } else if (res.status_code === "live") {
      if (!cacheData) { setState(0); toast(t("live_download_tips"), "error"); }
    } else if (!cacheData) {
      showError(res.status_code || "unknown");
    }
  } catch (e) {
    if (ctrl.signal.aborted) return;
    if (!cacheData) showError(e?.name === "TimeoutError" ? "timeout" : "unknown");
  }
}

async function runKeywordSearch(keyword) {
  const box = $("#search-results");
  const grid = $("#search-grid");
  box.hidden = false;
  grid.innerHTML = `<div class="sc-loading">${t("loading")}</div>`;
  try {
    const res = await apiSearch(keyword);
    const items = res.data?.items || [];
    grid.innerHTML = items.map((v) => `
      <button type="button" class="search-card" data-url="${v.url}">
        <img src="${v.thumbnail}" alt="" loading="lazy"/>
        <div class="sc-body"><div class="sc-title">${escapeHtml(v.title)}</div><div class="sc-dur">${fmtDuration(v.duration)}</div></div>
      </button>`).join("") || `<div>${t("no_data")}</div>`;
    grid.querySelectorAll(".search-card").forEach((c) => c.addEventListener("click", () => {
      inputEl.value = c.dataset.url;
      updateInputIcon();
      submit(true);
    }));
  } catch {
    grid.innerHTML = `<div>${t("no_data")}</div>`;
  }
}
const escapeHtml = (s) => String(s || "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

/* ---------------- result rendering ---------------- */
function mergeResources(cacheRes, sourceRes) {
  if (!cacheRes?.length) return { resources: sourceRes, cacheKeys: new Set() };
  let out = [...sourceRes];
  const cacheKeys = new Set();
  for (const r of cacheRes) {
    // remove same type+quality from source, then unshift cache copy (mirrors original)
    out = out.filter((x) => !(x.type === r.type && x.quality === r.quality));
    out.unshift({ ...r, isFast: KIND === "yt" ? 1 : (r.isFast || 0), download_mode: r.download_mode || "direct" });
    cacheKeys.add(r.type + ":" + r.quality);
  }
  return { resources: out, cacheKeys };
}

function renderResult(data, opts = {}) {
  lastResult = { data, cacheData: opts.cacheData || null };
  stopLoadingSim();
  setState(3);

  const merged = opts.cacheData ? mergeResources(opts.cacheData.resources, data.resources) : { resources: data.resources };
  const resources = merged.resources;
  const videos = resources.filter((r) => r.type === "video");
  const audios = resources.filter((r) => r.type === "audio");
  const pictures = resources.filter((r) => r.type === "picture");

  // direct (fast) links for popup fast-link banner
  lastDirect.video = videos.find((r) => r.download_url) || null;
  lastDirect.audio = audios.find((r) => r.download_url) || null;

  // preview: youtube embed iframe if we have an id, else thumbnail
  const vid = youtubeId(data.link || inputEl.value);
  const frame = $("#preview-frame"), thumb = $("#preview-thumb");
  if (vid) {
    frame.src = `https://www.youtube.com/embed/${vid}`;
    frame.hidden = false; thumb.hidden = true;
  } else if (data.thumbnail) {
    thumb.src = data.thumbnail; thumb.hidden = false; frame.hidden = true;
  }
  $("#result-title").textContent = data.title || "";
  $("#result-title-mobile").textContent = data.title || "";
  $("#result-duration").textContent = fmtDuration(data.duration);
  $("#result-duration-mobile").textContent = fmtDuration(data.duration);
  $("#result-nodata").hidden = resources.length > 0;
  $("#show-more-btn").hidden = !(videos.length > 5 || audios.length > 5 || pictures.length > 5);

  const groups = [];
  const order = KIND === "reddit"
    ? [["video", videos], ["picture", pictures], ["audio", audios]]
    : [["video", videos], ["audio", audios], ["picture", pictures]];
  for (const [type, list] of order) {
    if (list.length) groups.push(groupHtml(type, list, data));
  }
  $("#result-groups").innerHTML = groups.join("");

  // wire buttons
  $$("#result-groups .res-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const res = JSON.parse(btn.dataset.resource);
      onResourceClick(res, data);
    });
  });

  if (!opts.keepScroll) {
    const row = $("#input-row");
    const top = row.getBoundingClientRect().top + window.scrollY - 8;
    window.scrollTo({ top, behavior: "smooth" });
  }
  // title show-more toggle if clamped
  requestAnimationFrame(() => {
    const el = $("#result-title");
    const overflow = el.scrollHeight > el.clientHeight + 1;
    $("#title-toggle").hidden = !overflow;
  });
}

function groupHtml(type, list, data) {
  const icon = type === "video"
    ? '<svg viewBox="0 0 24 24"><rect x="2" y="5" width="20" height="14" rx="4" fill="#ff0033"/><path d="M10 9.5l5 2.5-5 2.5z" fill="#fff"/></svg>'
    : type === "audio"
      ? '<svg viewBox="0 0 24 24"><path d="M9 18V6l10-2v11.5" fill="none" stroke="#00c246" stroke-width="2" stroke-linejoin="round"/><circle cx="6.5" cy="18" r="2.5" fill="#00c246"/><circle cx="16.5" cy="15.5" r="2.5" fill="#00c246"/></svg>'
      : '<svg viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="2" fill="none" stroke="#00c246" stroke-width="2"/><circle cx="8.5" cy="10" r="1.6" fill="#00c246"/><path d="M4 18l5-5 3 3 3-4 5 6" fill="none" stroke="#00c246" stroke-width="2"/></svg>';
  const label = type === "video" ? t("video") : type === "audio" ? t("audio") : t("picture");
  const shown = expandedGroups ? list : list.slice(0, 5);
  const rows = shown.map((r) => {
    const badge = (r.output_format || r.format || (type === "audio" ? "MP3" : "MP4")).toUpperCase();
    const fast = r.isFast ? `<span class="fast-badge"><svg role="img" aria-label="fast" viewBox="0 0 24 24"><path d="M13 2L4 14h6l-1 8 9-12h-6z" fill="#fff"/></svg>${t("fast")}</span>` : "";
    return `<li class="res-row">
      <div class="res-left">
        <span class="format-badge">${escapeHtml(badge)}</span>
        <span class="res-quality">${escapeHtml(r.quality || "")}</span>
        <span class="res-size">${r.size > 0 ? fmtSize(r.size) : ""}</span>
      </div>
      <div class="res-btn-wrap">
        <button type="button" class="res-btn" data-resource='${escapeHtml(JSON.stringify(r))}'>${fast}
          <svg role="img" aria-label="download icon" viewBox="0 0 24 26"><path d="M12 2v13m0 0L6.5 9.5M12 15l5.5-5.5M4 20h16v3H4z" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" style="color:var(--brand-primary)"/></svg>
          <span>${t("download")}</span>
        </button>
      </div>
    </li>`;
  }).join("");
  return `<div class="group" data-group="${type}">
    <div class="group-head"><span class="gicon">${icon}</span><span>${label}</span></div>
    <ul class="res-list">${rows}</ul>
  </div>`;
}

$("#show-more-btn").addEventListener("click", () => {
  expandedGroups = !expandedGroups;
  if (lastResult) renderResult(lastResult.data, { cacheData: lastResult.cacheData, keepScroll: true });
});
$("#title-toggle").addEventListener("click", () => {
  const el = $("#result-title");
  const clamped = el.classList.toggle("clamp");
  $("#title-toggle").textContent = clamped ? t("show_more") : t("show_less");
});

/* ---------------- resource click / download popup ---------------- */
function directDownload(url) {
  const a = document.createElement("a");
  a.href = url;
  a.target = "_blank";
  a.rel = "noreferrer";
  document.body.appendChild(a);
  a.click();
  a.remove();
}

let dlTaskId = null;
let dlPollTimer = null;
let dlCurrent = null; // {resource, data}

function onResourceClick(res, data) {
  if (res.download_url && res.download_mode === "direct") {
    directDownload(res.download_url);
    return;
  }
  if (res.download_url && res.isFast) {
    directDownload(res.download_url);
    return;
  }
  openDownloadPopup(res, data);
}

function fillPopupMeta(res, data, suffix) {
  const thumb = data.thumbnail || "";
  $("#dl-thumb-" + suffix).style.backgroundImage = thumb ? `url("${thumb}")` : "none";
  $("#dl-meta-title-" + suffix).textContent = data.title || "";
  $("#dl-meta-duration-" + suffix).textContent = fmtDuration(data.duration);
  $("#dl-meta-type-" + suffix).textContent = res.output_format === "wav" ? "WAV" : `${res.type} ${res.quality || ""}`;
}
function fillFastLink(elId, res) {
  const el = $(elId);
  const direct = res.type === "audio" ? lastDirect.audio : lastDirect.video;
  if (direct && direct.download_url && direct !== res) {
    const tip = res.type === "audio" ? t("fast_link_tips_music") : t("fast_link_tips");
    el.innerHTML = `<a href="${direct.download_url}" target="_blank" rel="noreferrer">${escapeHtml(tip.replace("{quality}", direct.quality || ""))}</a>`;
    el.hidden = false;
  } else {
    el.hidden = true;
    el.innerHTML = "";
  }
}

function openDownloadPopup(res, data) {
  dlCurrent = { res, data };
  $("#dl-overlay").hidden = false;
  $("#dl-running").hidden = false;
  $("#dl-success").hidden = true;
  $("#dl-failed").hidden = true;
  const isAudio = res.type === "audio";
  $("#dl-title").textContent = isAudio ? t("dl_title_music") : t("dl_title");
  $("#dl-success-title").textContent = isAudio ? t("dl_ready_music") : t("dl_ready");
  fillPopupMeta(res, data, "run");
  fillPopupMeta(res, data, "ok");
  fillFastLink("#dl-fast-link-run", res);
  fillFastLink("#dl-fast-link", res);
  startCreateTask(res);
}

async function startCreateTask(res) {
  clearPoll();
  $("#dl-running").hidden = false;
  $("#dl-success").hidden = true;
  $("#dl-failed").hidden = true;
  setDlProgress(10);
  try {
    const r = await fetch("/api/download/create", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ request: res.resource_content })
    }).then((x) => x.json());
    if (r.status === 2) { closeDownloadPopup(false); $("#limit-overlay").hidden = false; return; }
    if (r.status !== 1) throw new Error("create failed");
    if (r.data?.download_link) { showDlSuccess(r.data.download_link); return; }
    dlTaskId = r.data.task_id;
    pollProgress();
  } catch {
    showDlFailed();
  }
}
function setDlProgress(p) {
  const fill = $("#dl-progress-fill");
  fill.style.width = Math.max(10, Math.min(100, p)) + "%";
  fill.classList.toggle("done", p >= 100);
}
function pollProgress() {
  clearPoll();
  dlPollTimer = setInterval(async () => {
    if (!dlTaskId) return;
    try {
      const r = await fetch(`/api/download/progress?task_id=${dlTaskId}`).then((x) => x.json());
      if (r.status === "running") setDlProgress(Math.max(10, r.progress || 10));
      else if (r.status === "success") { clearPoll(); showDlSuccess(r.download_link); }
      else if (r.status === "failed") { clearPoll(); showDlFailed(); }
    } catch { /* keep polling */ }
  }, 1200);
}
function clearPoll() { if (dlPollTimer) { clearInterval(dlPollTimer); dlPollTimer = null; } }
function showDlSuccess(link) {
  setDlProgress(100);
  $("#dl-running").hidden = true;
  $("#dl-failed").hidden = true;
  $("#dl-success").hidden = false;
  const btn = $("#dl-now-btn");
  btn.href = link;
  fillFastLink("#dl-fast-link", dlCurrent.res);
}
function showDlFailed() {
  $("#dl-running").hidden = true;
  $("#dl-success").hidden = true;
  $("#dl-failed").hidden = false;
}
function closeDownloadPopup(cancel = true) {
  clearPoll();
  if (cancel && dlTaskId) {
    fetch("/api/download/cancel", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ task_id: dlTaskId })
    }).catch(() => {});
  }
  dlTaskId = null;
  $("#dl-overlay").hidden = true;
}
$("#dl-close").addEventListener("click", () => closeDownloadPopup(true));
$("#dl-overlay").addEventListener("click", (e) => { if (e.target === e.currentTarget) closeDownloadPopup(true); });
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") { closeDownloadPopup(true); $("#limit-overlay").hidden = true; $("#fb-overlay").hidden = true; }
});
$("#dl-retry-btn").addEventListener("click", () => { if (dlCurrent) startCreateTask(dlCurrent.res); });
$("#dl-other-btn").addEventListener("click", () => closeDownloadPopup(false));
$("#limit-close").addEventListener("click", () => ($("#limit-overlay").hidden = true));
$("#limit-ok").addEventListener("click", () => ($("#limit-overlay").hidden = true));

/* ---------------- share / feedback ---------------- */
$("#share-btn").addEventListener("click", async () => {
  const url = location.href;
  if (navigator.share) { try { await navigator.share({ url }); } catch {} }
  else { try { await navigator.clipboard.writeText(url); toast("Link copied"); } catch { toast(url); } }
});

let fbImages = []; // uploaded urls
$("#feedback-btn").addEventListener("click", () => { $("#fb-overlay").hidden = false; });
$("#fb-close").addEventListener("click", () => ($("#fb-overlay").hidden = true));
$("#fb-overlay").addEventListener("click", (e) => { if (e.target === e.currentTarget) $("#fb-overlay").hidden = true; });
$("#fb-add-img").addEventListener("click", () => $("#fb-file-input").click());
$("#fb-file-input").addEventListener("change", async (e) => {
  const file = e.target.files[0];
  e.target.value = "";
  if (!file) return;
  if (file.size >= 5 * 1024 * 1024) { toast(t("fb_oversize"), "error"); return; }
  const preview = URL.createObjectURL(file);
  const img = document.createElement("img");
  img.src = preview;
  $("#fb-images").appendChild(img);
  try {
    const fd = new FormData();
    fd.append("file", file);
    const r = await fetch("/api/upload-img?scenario=feedback", { method: "POST", body: fd }).then((x) => x.json());
    if (r.data) fbImages.push(r.data);
  } catch {}
});
$("#fb-submit").addEventListener("click", async () => {
  const email = $("#fb-email").value.trim();
  const content = $("#fb-content").value.trim();
  if (!email) { toast(t("fb_email"), "error"); return; }
  if (!content) { toast(t("fb_content"), "error"); return; }
  try {
    await fetch("/api/feedback", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, content, img_url_list: fbImages, url: location.pathname })
    });
    toast(t("fb_success"), "success");
    $("#fb-overlay").hidden = true;
    $("#fb-email").value = ""; $("#fb-content").value = "";
    $("#fb-images").innerHTML = ""; fbImages = [];
  } catch { toast("Failed to submit feedback!", "error"); }
});

/* ---------------- init ---------------- */
renderStatic();
setLang("en", "English");
applyKind();

// original fetches the visitor country on load (used for limits/ads)
fetch("/api/server_country").catch(() => {});

// auto-parse: ?type=analysis-now&url=..., /watch?v=..., /shorts/<id>
(function autoParse() {
  const qs = new URLSearchParams(location.search);
  let url = "";
  if (qs.get("type") === "analysis-now" && qs.get("url")) url = qs.get("url").trim();
  else if (/^\/(watch|shorts)(\/|$)/.test(location.pathname)) {
    url = `https://www.youtube.com${location.pathname}${location.search}`;
  }
  if (url && KIND === "yt") {
    inputEl.value = url;
    updateInputIcon();
    setTimeout(() => submit(true), 300);
  }
})();
updateInputIcon();
