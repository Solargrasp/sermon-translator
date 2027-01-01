// 한국어 / English interface.
//
// The pages are written in English. When Korean is chosen, this file translates everything the
// operator sees: the page text, messages the app shows later (status, warnings, problems, test
// results), tooltips, placeholders and pop-up questions. It watches the page, so text that
// other scripts set later is translated too. Captions are never touched.
//
// To add a translation: put the exact English text (spaces collapsed) in KO, or, for text with
// changing parts (numbers, names), add a pattern to PATTERNS. Text with no entry stays English.

const KO = {
  // ---- header & modes ----
  "Sermon Translator": "설교 번역기",
  "Hybrid": "하이브리드",
  "local speech · cloud translation": "음성 인식은 이 컴퓨터 · 번역은 클라우드",
  "Full Local": "완전 로컬",
  "offline": "오프라인",
  "Full Cloud": "완전 클라우드",
  "light on laptop": "노트북 부담 적음",
  "Audience screen": "청중 화면",
  "Audience screen: On": "청중 화면: 켜짐",
  "Show captions on the projector (Windows + P → Extend)": "프로젝터에 자막 표시 (Windows + P → 확장)",
  "Blank": "화면 가리기",
  "Blanked": "가려짐",
  "Hide captions on the projector (keyboard: B)": "프로젝터의 자막 숨기기 (키보드: B)",
  "Clear text": "텍스트 지우기",
  "Clear the captions on this screen, the projector and phones": "이 화면, 프로젝터, 휴대폰의 자막을 모두 지웁니다",
  "Idle": "대기 중",
  "● Live": "● 진행 중",
  "Start": "시작",
  "Stop": "정지",
  "Switch the app to English": "앱을 영어로 표시",
  "Switch the app to Korean": "앱을 한국어로 표시",

  // ---- live tab ----
  "Live": "실시간",
  "Settings": "설정",
  "API keys": "API 키",
  "Glossary": "용어집",
  "Audience screen preview": "청중 화면 미리보기",
  "Projector preview": "프로젝터 미리보기",
  "Text size": "글자 크기",
  "Line spacing": "줄 간격",
  "Tight": "좁게",
  "Normal": "보통",
  "Wide": "넓게",
  "The screen shows as many recent lines as fit; older ones fade out at the top.": "화면에 들어가는 만큼 최근 줄을 보여주고, 오래된 줄은 위쪽에서 흐려지며 사라집니다.",
  "Show Korean": "한국어 원문 표시",
  "Phone QR in corner": "구석에 휴대폰용 QR 코드",
  "Audio input": "오디오 입력",
  "System default input": "시스템 기본 입력",
  "Voice threshold": "음성 기준선",
  "Voice detection": "음성 감지",
  "Automatic": "자동",
  "Manual": "수동",
  "For best accuracy, connect the church soundboard's output instead of using the laptop microphone.":
    "가장 정확하게 하려면 노트북 마이크 대신 교회 음향 콘솔의 출력을 연결하세요.",
  "Sound louder than the line counts as voice. Set it just above where the bar sits when nobody is speaking, and below where it goes when the pastor speaks.":
    "선보다 큰 소리를 음성으로 인식합니다. 아무도 말하지 않을 때 막대가 있는 위치보다 조금 위, 목사님이 말씀하실 때 올라가는 위치보다는 아래로 맞추세요.",
  "Learns the room's background noise by itself. The line shows the current threshold; switch to Manual if speech is missed or noise gets through.":
    "공간의 배경 소음을 스스로 학습합니다. 선은 현재 기준선을 보여줍니다. 말소리를 놓치거나 소음이 들어오면 수동으로 바꾸세요.",
  "Performance": "성능",
  "Caption length": "캡션 길이",
  "This sermon": "오늘 설교",
  "Bible passage": "성경 본문",
  "Topic or title": "주제 또는 제목",
  "e.g. 히브리서 10:19-25": "예: 히브리서 10:19-25",
  "e.g. 믿음으로 나아가자 (Drawing near in faith)": "예: 믿음으로 나아가자",
  "Helps recognise and translate the passage, names and theme. Works in Korean or English; Korean also helps speech recognition. Can be changed during a service. Never shown to the audience.":
    "본문, 이름, 주제를 더 잘 알아듣고 번역하도록 돕습니다. 한국어나 영어 모두 됩니다(한국어는 음성 인식에도 도움이 됩니다). 예배 중에도 바꿀 수 있으며, 청중 화면에는 표시되지 않습니다.",
  "Clear": "지우기",
  "Changes apply right away, even during a service.": "예배 중에도 바로 적용됩니다.",
  "Aim for about": "캡션 하나에 약",
  "of speech per caption": "분량의 말 담기",
  "Never longer than": "최대 길이:",
  "A pause of": "멈춤이",
  "ends a caption": "이어지면 캡션 나누기",
  "Join pieces shorter than": "",
  "with the next": "보다 짧은 조각은 다음 말과 합치기",
  "— (off)": "— (끔)",
  "Shorter = captions appear sooner, but with less context. Longer = fuller sentences, a few seconds later. Short pieces that don't finish a sentence (e.g. “그래서 우리가”) wait up to 2.5 s to be joined with what comes next.":
    "짧게 하면 캡션이 빨리 나오지만 문맥이 줄어듭니다. 길게 하면 더 완전한 문장이 몇 초 늦게 나옵니다. 문장이 끝나지 않은 짧은 조각(예: “그래서 우리가”)은 다음 말과 합쳐지도록 최대 2.5초 기다립니다.",
  "Back to recommended (4 s · 7 s · 450 ms · 4 words)": "권장값으로 되돌리기 (4초 · 7초 · 450ms · 4단어)",
  "Remove this line from every screen": "모든 화면에서 이 줄 지우기",
  "Behind speaker (avg of last 10)": "설교자보다 늦은 시간 (최근 10개 평균)",
  "Recognition speed": "인식 속도",
  "Seconds of processing per second of speech. Under 1.0× keeps up; over 1.0× falls behind.":
    "말 1초를 처리하는 데 걸리는 시간입니다. 1.0× 미만이면 따라가고, 1.0× 이상이면 점점 늦어집니다.",
  "Speech recognition": "음성 인식",
  "Translation": "번역",
  "Offline fallback": "오프라인 예비 번역",
  "none": "없음",
  "Phone viewer": "휴대폰 보기",
  "QR code for phone viewer": "휴대폰 보기용 QR 코드",
  "Phones must be on the same Wi-Fi as this computer. Allow the app through the firewall if asked.":
    "휴대폰이 이 컴퓨터와 같은 Wi-Fi에 연결되어 있어야 합니다. 방화벽 허용을 묻는 창이 뜨면 허용하세요.",
  "Projector / OBS overlay": "프로젝터 / OBS 오버레이",
  "Transcripts": "기록",
  "Transcript saving is off.": "기록 저장이 꺼져 있습니다.",
  "Running in a browser: the audience screen opens as a new window — drag it to the projector and press F11.":
    "브라우저에서 실행 중입니다. 청중 화면이 새 창으로 열리면 프로젝터 화면으로 끌어다 놓고 F11을 누르세요.",
  "Only one screen detected. Press Windows + P and choose “Extend” (Mac: System Settings → Displays → Extended), then open the audience screen.":
    "화면이 하나만 감지되었습니다. Windows + P를 누르고 “확장”을 선택한 뒤(Mac: 시스템 설정 → 디스플레이 → 확장) 청중 화면을 여세요.",
  "Nothing is being recognised.": "음성이 인식되지 않고 있습니다.",
  "Nothing is being translated.": "번역이 되지 않고 있습니다.",
  "No speech detected.": "말소리가 감지되지 않습니다.",
  "Couldn't start.": "시작할 수 없습니다.",
  "Falling behind.": "자막이 늦어지고 있습니다.",
  "Open API keys": "API 키 열기",
  "Open settings": "설정 열기",
  "(keeping up)": "(잘 따라가는 중)",
  "(too slow)": "(너무 느림)",

  // ---- settings tab ----
  "Languages": "언어",
  "English": "영어",
  "Japanese (experimental)": "일본어 (실험 기능)",
  "Speech recognition (local)": "음성 인식 (이 컴퓨터)",
  "Whisper model": "Whisper 모델",
  "large-v3-turbo (recommended)": "large-v3-turbo (권장)",
  "large-v3 (most accurate, slower)": "large-v3 (가장 정확, 느림)",
  "medium (weaker laptops)": "medium (성능 낮은 노트북)",
  "small (low accuracy for Korean)": "small (한국어 정확도 낮음)",
  "Run speech recognition on": "음성 인식 실행 장치",
  "Automatic (recommended)": "자동 (권장)",
  "Graphics card: AMD, Intel Arc or NVIDIA (whisper.cpp)": "그래픽카드: AMD, Intel Arc, NVIDIA (whisper.cpp)",
  "Processor, or NVIDIA with the NVIDIA edition (faster-whisper)": "프로세서, 또는 NVIDIA 버전의 NVIDIA 카드 (faster-whisper)",
  "Automatic uses your graphics card when there is one. Windows only; Macs always use the Apple chip's GPU.":
    "자동은 그래픽카드가 있으면 그래픽카드를 사용합니다. Windows 전용이며, Mac은 항상 Apple 칩의 GPU를 사용합니다.",
  "Cloud translation (Claude)": "클라우드 번역 (Claude)",
  "Model": "모델",
  "Effort": "번역 정성도",
  "low (fastest, recommended for live)": "low (가장 빠름, 실시간에 권장)",
  "medium": "medium (중간)",
  "high (slower)": "high (느림)",
  "Local translation (Ollama)": "로컬 번역 (Ollama)",
  "Ollama model": "Ollama 모델",
  "Ollama address": "Ollama 주소",
  "If cloud translation fails, use Ollama": "클라우드 번역이 실패하면 Ollama 사용",
  "Test translation": "번역 테스트",
  "Test Claude": "Claude 테스트",
  "Test Ollama": "Ollama 테스트",
  "Translating…": "번역 중…",
  "Testing…": "테스트 중…",
  "Timing (advanced)": "타이밍 (고급)",
  "Pause that ends a chunk (ms)": "구간을 끝내는 멈춤 길이 (ms)",
  "Cut at shorter pauses after (seconds)": "이 시간이 지나면 짧은 멈춤에서도 자르기 (초)",
  "Maximum chunk length (seconds)": "최대 구간 길이 (초)",
  "Shorter chunks = captions sooner but less context per chunk. Defaults target 3–5 s.":
    "구간이 짧을수록 자막이 빨리 나오지만 문맥이 줄어듭니다. 기본값은 3–5초를 목표로 합니다.",
  "Other": "기타",
  "Allow phones on the network to view (restart required)": "같은 네트워크의 휴대폰에서 보기 허용 (재시작 필요)",
  "Save transcripts": "기록 저장",
  "Save settings": "설정 저장",
  "Saved ✓": "저장됨 ✓",
  "Usage & costs": "사용량 및 비용",
  "Estimated cost of each past service (tokens, minutes, dollars). Opens in your web browser; hidden while a service is live.":
    "지난 예배별 예상 비용(토큰, 시간, 달러)입니다. 웹 브라우저에서 열리며, 예배 진행 중에는 숨겨집니다.",
  "Open usage & costs ↗": "사용량 및 비용 열기 ↗",
  "Interface language": "화면 언어",

  // ---- portable mode ----
  "Portable mode (USB drive)": "휴대용 모드 (USB 드라이브)",
  "Also keep my API key on the drive": "API 키도 드라이브에 저장",
  "Anyone who has the drive could use the key. Setting a monthly spending limit in the Anthropic console limits the risk.":
    "드라이브를 가진 사람은 누구나 키를 사용할 수 있습니다. Anthropic 콘솔에서 월 사용 한도를 설정하면 위험을 줄일 수 있습니다.",
  "Turn on portable mode": "휴대용 모드 켜기",
  "Prepare this drive for offline use": "이 드라이브를 오프라인용으로 준비",
  "Drive ready for offline use ✓": "드라이브가 오프라인용으로 준비됨 ✓",
  "Turn off portable mode": "휴대용 모드 끄기",
  "Available in the installed app. Install it onto your USB drive (Windows installer: tick “Portable”), or copy the Mac app onto the drive, then turn it on here.":
    "설치된 앱에서 사용할 수 있습니다. USB 드라이브에 설치하거나(Windows 설치 프로그램에서 “Portable” 체크) Mac 앱을 드라이브에 복사한 뒤 여기에서 켜세요.",
  "macOS is running this app from a temporary copy. Move it with Finder onto your drive (or into Applications), then open it again.":
    "macOS가 이 앱을 임시 사본에서 실행하고 있습니다. Finder로 드라이브(또는 응용 프로그램 폴더)로 옮긴 뒤 다시 여세요.",
  "Settings, glossary, transcripts and usage on this drive": "설정, 용어집, 기록, 사용량이 이 드라이브에 저장됨",
  "API key on this drive": "API 키가 이 드라이브에 있음",
  "No API key on this drive (fine for Full Local mode)": "이 드라이브에 API 키 없음 (완전 로컬 모드에서는 괜찮음)",
  "Not enough free space.": "남은 공간이 부족합니다.",
  "This drive is FAT32, which can't store files over 4 GB (the translation model is 4.7 GB). Reformat it as exFAT to use offline translation; reformatting erases the drive.":
    "이 드라이브는 FAT32라서 4GB가 넘는 파일을 저장할 수 없습니다(번역 모델은 4.7GB). 오프라인 번역을 쓰려면 exFAT로 포맷하세요. 포맷하면 드라이브의 내용이 지워집니다.",
  "Turn off portable mode? The data on the drive is kept. After restarting, the app uses this computer's own settings again.":
    "휴대용 모드를 끌까요? 드라이브의 데이터는 그대로 남습니다. 다시 시작하면 이 컴퓨터의 설정을 다시 사용합니다.",
  "Portable mode will be off after you restart Sermon Translator.": "설교 번역기를 다시 시작하면 휴대용 모드가 꺼집니다.",

  // ---- API keys tab ----
  "Anthropic (Claude)": "Anthropic (Claude)",
  "Required for Hybrid & Full Cloud": "하이브리드 및 완전 클라우드에 필수",
  "Get a key at console.anthropic.com.": "console.anthropic.com에서 키를 발급받으세요.",
  "Anthropic API key": "Anthropic API 키",
  "Speech recognition (Full Cloud only)": "음성 인식 (완전 클라우드 전용)",
  "Optional": "선택",
  "Use for Full Cloud": "완전 클라우드에서 사용할 서비스",
  "ElevenLabs Scribe (about US$0.22 per hour of audio)": "ElevenLabs Scribe (오디오 1시간당 약 US$0.22)",
  "OpenAI (about US$0.36 per hour of audio)": "OpenAI (오디오 1시간당 약 US$0.36)",
  "ElevenLabs API key": "ElevenLabs API 키",
  "Get a key at elevenlabs.io → Developers → API keys.": "elevenlabs.io → Developers → API keys에서 키를 발급받으세요.",
  "OpenAI API key": "OpenAI API 키",
  "Get a key at platform.openai.com.": "platform.openai.com에서 키를 발급받으세요.",
  "ElevenLabs model": "ElevenLabs 모델",
  "Test speech recognition": "음성 인식 테스트",
  "Save the key first. Tests the provider chosen above: key, permissions and model.":
    "먼저 키를 저장하세요. 위에서 선택한 서비스의 키, 권한, 모델을 확인합니다.",
  "Save keys": "키 저장",
  "Keys are stored in your computer's secure credential store (Keychain / Credential Manager), or on the drive in portable mode. Leave a box empty to keep the saved key.":
    "키는 컴퓨터의 보안 저장소(키체인 / 자격 증명 관리자)에, 휴대용 모드에서는 드라이브에 저장됩니다. 칸을 비워 두면 저장된 키가 유지됩니다.",
  "✓ Key saved": "✓ 키 저장됨",
  "No key saved": "저장된 키 없음",
  "No API keys needed: everything runs on this computer.": "API 키가 필요 없습니다. 모든 작업이 이 컴퓨터에서 실행됩니다.",

  // ---- glossary ----
  "Terms that should always be heard and translated the same way: your church's name, pastors' names, ministries, recurring phrases.":
    "항상 같은 방식으로 알아듣고 번역해야 하는 용어입니다: 교회 이름, 목사님 성함, 사역 이름, 자주 쓰는 표현.",
  "Open glossary editor": "용어집 편집기 열기",
  "Search terms": "용어 검색",
  "Search terms…": "용어 검색…",
  "Import CSV": "CSV 가져오기",
  "Export CSV": "CSV 내보내기",
  "Load terms from a spreadsheet (.csv)": "스프레드시트(.csv)에서 용어 불러오기",
  "Save the glossary as a spreadsheet (.csv)": "용어집을 스프레드시트(.csv)로 저장",
  "+ Add term": "+ 용어 추가",
  "Glossary terms": "용어집 용어",
  "Korean": "한국어",
  "(what the pastor says)": "(목사님이 말하는 표현)",
  "Japanese": "일본어",
  "(optional)": "(선택)",
  "Exact": "정확히",
  "Always output exactly this text": "항상 이 텍스트 그대로 출력",
  "Delete": "삭제",
  "Delete this term": "이 용어 삭제",
  "Close": "닫기",
  "Close glossary": "용어집 닫기",
  "No terms match your search.": "검색과 일치하는 용어가 없습니다.",
  "Edit as text": "텍스트로 편집",
  "Edit as table": "표로 편집",
  "Reset to defaults": "기본값으로 되돌리기",
  "Cancel": "취소",
  "Save": "저장",
  "Korean is missing": "한국어가 비어 있습니다",
  "English is missing": "영어가 비어 있습니다",
  "Remove the “=” sign": "“=” 기호를 지우세요",
  " · unsaved changes": " · 저장되지 않은 변경 사항",
  "e.g. New Life Church": "예: New Life Church",
  "Replace the whole glossary with the default list of church terms? Your own terms will be removed. People are kept.":
    "용어집 전체를 기본 교회 용어 목록으로 바꿀까요? 직접 추가한 용어는 삭제됩니다. 사람 목록은 그대로 유지됩니다.",
  // people tab
  "Glossary sections": "용어집 구분",
  "Terms": "용어",
  "People": "사람",
  "+ Add person": "+ 사람 추가",
  "Search people…": "사람 검색…",
  "People in your church: pastors, elders, members, guest speakers. Their full Korean name is given to speech recognition first, so it is heard correctly, and the English name is always spelled exactly as you write it here. With a title (e.g. 목사님), “최 목사님” also becomes “Pastor Choi”.":
    "교회의 사람들: 목사님, 장로님, 성도, 초청 강사. 한국어 성함은 음성 인식에 가장 먼저 전달되어 정확히 알아듣고, 영어 이름은 여기에 쓴 그대로 표시됩니다. 직분(예: 목사님)을 넣으면 “최 목사님”도 “Pastor Choi”가 됩니다.",
  "(Korean last name)": "(한국어 성)",
  "(Korean first name)": "(한국어 이름)",
  "(title, optional)": "(선택)",
  "English first name": "영어 이름 (First)",
  "English last name": "영어 성 (Last)",
  "Shown as": "자막 표시",
  "No people yet. Press “+ Add person”.": "아직 사람이 없습니다. “+ 사람 추가”를 누르세요.",
  "No people match your search.": "검색과 일치하는 사람이 없습니다.",
  "Delete this person": "이 사람 삭제",
  "Korean last name is missing": "한국어 성이 비어 있습니다",
  "Korean first name is missing": "한국어 이름이 비어 있습니다",
  "English name is missing": "영어 이름이 비어 있습니다",
  "e.g. 최": "예: 최",
  "e.g. 유진": "예: 유진",
  "e.g. 목사님": "예: 목사님",
  "e.g. Yujin": "예: Yujin",
  "e.g. Choi": "예: Choi",
  "Discard your unsaved glossary changes?": "저장하지 않은 용어집 변경 사항을 버릴까요?",
  "Import glossary": "용어집 가져오기",
  "Show terms that will change": "바뀔 용어 보기",
  "Show skipped rows": "건너뛴 줄 보기",
  "Replace whole list": "전체 목록 바꾸기",
  "Add & update": "추가 및 업데이트",
  "No usable terms found. The file needs at least two columns: Korean and English.":
    "사용할 수 있는 용어가 없습니다. 파일에 한국어와 영어, 최소 두 개의 열이 있어야 합니다.",
  "now exact": "이제 정확히 출력",
  "no longer exact": "더 이상 정확히 출력 안 함",
  "Korean is empty": "한국어가 비어 있습니다",
  "Save As": "다른 이름으로 저장",

  // ---- before Start (offline popup) ----
  "Offline translation (Ollama) not found": "오프라인 번역(Ollama)을 찾을 수 없습니다",
  "Translation model not downloaded": "번역 모델이 다운로드되지 않았습니다",
  "Speech model not downloaded yet": "음성 모델이 아직 다운로드되지 않았습니다",
  "Ollama translates on this computer without internet. Full Local mode needs it.":
    "Ollama는 인터넷 없이 이 컴퓨터에서 번역합니다. 완전 로컬 모드에는 꼭 필요합니다.",
  "Ollama translates on this computer without internet. In Hybrid mode it's an optional backup, used only if the internet drops.":
    "Ollama는 인터넷 없이 이 컴퓨터에서 번역합니다. 하이브리드 모드에서는 인터넷이 끊길 때만 쓰는 선택 예비 수단입니다.",
  "Choose Ollama location…": "Ollama 위치 선택…",
  "If Ollama is already on this computer or a drive": "Ollama가 이미 이 컴퓨터나 드라이브에 있는 경우",
  "Download Ollama": "Ollama 다운로드",
  "Download": "다운로드",
  "Use cloud translation instead": "대신 클라우드 번역 사용",
  "Switch to Hybrid mode (needs an Anthropic API key)": "하이브리드 모드로 전환 (Anthropic API 키 필요)",
  "Continue without offline backup": "오프라인 예비 없이 계속",
  "Cloud translation only; you won't be asked again": "클라우드 번역만 사용합니다. 다시 묻지 않습니다",
  "Where is Ollama? Paste the full path to ollama.exe (Windows) or Ollama.app (Mac):":
    "Ollama가 어디에 있나요? ollama.exe(Windows) 또는 Ollama.app(Mac)의 전체 경로를 붙여넣으세요:",
  "Download complete.": "다운로드가 완료되었습니다.",
  "The download didn't finish.": "다운로드가 끝나지 않았습니다.",
  "Starting…": "시작하는 중…",
  "speech model": "음성 모델",
  "translation model": "번역 모델",
  "optional": "선택",

  // ---- status & loading messages from the app ----
  "Listening": "듣는 중",
  "Stopped": "정지됨",
  "Preparing…": "준비 중…",
  "Loading…": "불러오는 중…",
  "Connecting translator…": "번역기 연결 중…",
  "Loading local translation model…": "로컬 번역 모델 불러오는 중…",
  "Connecting to cloud speech recognition…": "클라우드 음성 인식에 연결하는 중…",
  "Connecting to ElevenLabs speech recognition…": "ElevenLabs 음성 인식에 연결하는 중…",
  "No usable graphics card found by Vulkan; running on the processor…":
    "Vulkan이 사용할 수 있는 그래픽카드를 찾지 못했습니다. 프로세서에서 실행합니다…",
  "NVIDIA card found but GPU support isn't installed. Using the CPU (slower). Install the NVIDIA edition for faster speech recognition…":
    "NVIDIA 카드가 있지만 GPU 지원이 설치되지 않았습니다. CPU를 사용합니다(느림). 더 빠른 음성 인식을 위해 NVIDIA 버전을 설치하세요…",
  "Downloading Ollama (offline translation engine)…": "Ollama(오프라인 번역 엔진) 다운로드 중…",
  "Unpacking Ollama onto the drive…": "Ollama를 드라이브에 압축 해제하는 중…",
  "Cloud translation unavailable, using local translator for this line.":
    "클라우드 번역을 사용할 수 없어 이 줄은 로컬 번역기로 번역했습니다.",
  "Add an Anthropic API key (API keys tab), or switch to Full Local mode.":
    "Anthropic API 키를 추가하거나(API 키 탭) 완전 로컬 모드로 바꾸세요.",
  "Sound is coming in, but no speech has been detected for 30 seconds.":
    "소리는 들어오지만 30초 동안 말소리가 감지되지 않았습니다.",
  "Lower the manual voice threshold (Live → Voice detection): the line on the level meter should be just above the level when nobody is speaking.":
    "수동 음성 기준선을 낮추세요(실시간 → 음성 감지). 레벨 미터의 선이 아무도 말하지 않을 때의 레벨보다 조금 위에 있어야 합니다.",
  "If someone is talking, bring the microphone closer or raise its level, or set the voice threshold by hand (Live → Voice detection → Manual).":
    "누군가 말하고 있다면 마이크를 가까이 하거나 음량을 올리거나, 음성 기준선을 직접 설정하세요(실시간 → 음성 감지 → 수동).",

  // ---- errors from the app ----
  "Full Cloud mode needs an OpenAI API key (Settings → API keys).": "완전 클라우드 모드에는 OpenAI API 키가 필요합니다(API 키 탭).",
  "Full Cloud mode with ElevenLabs needs an ElevenLabs API key (API keys tab).": "ElevenLabs를 쓰는 완전 클라우드 모드에는 ElevenLabs API 키가 필요합니다(API 키 탭).",
  "Cloud translation needs an Anthropic API key (Settings → API keys).": "클라우드 번역에는 Anthropic API 키가 필요합니다(API 키 탭).",
  "The graphics-card speech engine isn't included in this build.": "이 버전에는 그래픽카드 음성 엔진이 포함되어 있지 않습니다.",
  "The graphics-card speech engine didn't start in time.": "그래픽카드 음성 엔진이 제시간에 시작되지 않았습니다.",
  "Portable mode is only available in the installed app.": "휴대용 모드는 설치된 앱에서만 사용할 수 있습니다.",
  "Offline translation (Ollama) isn't set up yet. Press Start to choose or download it.":
    "오프라인 번역(Ollama)이 아직 준비되지 않았습니다. 시작을 눌러 위치를 선택하거나 다운로드하세요.",
  "Offline translation (Ollama) wasn't found. Press Start to choose or download it.":
    "오프라인 번역(Ollama)을 찾지 못했습니다. 시작을 눌러 위치를 선택하거나 다운로드하세요.",
  "Ollama on the drive didn't start in time.": "드라이브의 Ollama가 제시간에 시작되지 않았습니다.",
  "The Ollama download didn't contain the program. Please try again later.": "다운로드한 Ollama에 프로그램이 없습니다. 나중에 다시 시도하세요.",
  "That doesn't look like Ollama. Choose ollama.exe (Windows) or Ollama.app (Mac).": "Ollama가 아닌 것 같습니다. ollama.exe(Windows) 또는 Ollama.app(Mac)을 선택하세요.",
  "Ollama wasn't found there. Choose ollama.exe (Windows) or Ollama.app (Mac).": "그 위치에서 Ollama를 찾지 못했습니다. ollama.exe(Windows) 또는 Ollama.app(Mac)을 선택하세요.",
  "Ollama isn't available to download the translation model.": "번역 모델을 다운로드할 Ollama를 사용할 수 없습니다.",
  "Offline translation on this drive didn't start. Try Settings → Portable mode → Prepare this drive again.":
    "이 드라이브의 오프라인 번역이 시작되지 않았습니다. 설정 → 휴대용 모드 → 이 드라이브 준비를 다시 해 보세요.",
  "Only available on this computer.": "이 컴퓨터에서만 사용할 수 있습니다.",
  "Stop translation first.": "먼저 번역을 정지하세요.",
  "Portable mode is off.": "휴대용 모드가 꺼져 있습니다.",
  "Stop translation before preparing the drive.": "드라이브를 준비하기 전에 번역을 정지하세요.",
  "Stop translation before changing settings.": "설정을 바꾸기 전에 번역을 정지하세요.",
  "A live translation is running.": "실시간 번역이 진행 중입니다.",
  "This drive is formatted as FAT32, which can't hold files over 4 GB. Reformat it as exFAT first (this erases it).":
    "이 드라이브는 FAT32 형식이라 4GB가 넘는 파일을 저장할 수 없습니다. 먼저 exFAT로 포맷하세요(내용이 지워집니다).",
  "This part of Sermon Translator only works on the translation computer.": "이 기능은 번역하는 컴퓨터에서만 작동합니다.",
  "Failed to fetch": "앱에 연결할 수 없습니다",
  "Not Found": "찾을 수 없음",

  // ---- speed tips (joined into the "too slow" warning) ----
  "this laptop's built-in graphics may be slower than its processor: try Settings → Run speech recognition on → \"Processor\"":
    "이 노트북의 내장 그래픽은 프로세서보다 느릴 수 있습니다. 설정 → 음성 인식 실행 장치 → \"프로세서\"를 시도해 보세요",
  "if this PC has an AMD or Intel Arc graphics card, choose Settings → Run speech recognition on → \"Graphics card\"; with an NVIDIA card, install the NVIDIA edition":
    "이 PC에 AMD 또는 Intel Arc 그래픽카드가 있다면 설정 → 음성 인식 실행 장치 → \"그래픽카드\"를 선택하세요. NVIDIA 카드라면 NVIDIA 버전을 설치하세요",
  "choose a smaller Whisper model in Settings (\"medium\", or \"small\" on slow laptops)":
    "설정에서 더 작은 Whisper 모델을 선택하세요(\"medium\", 느린 노트북은 \"small\")",
  "or switch to Full Cloud mode (ElevenLabs or OpenAI), which keeps up on any computer":
    "또는 어떤 컴퓨터에서도 잘 따라가는 완전 클라우드 모드(ElevenLabs 또는 OpenAI)로 바꾸세요",

  // ---- engine labels ----
  "Apple chip's GPU": "Apple 칩의 GPU",
  "graphics card (whisper.cpp)": "그래픽카드 (whisper.cpp)",
  "processor": "프로세서",
  "NVIDIA graphics card (CUDA)": "NVIDIA 그래픽카드 (CUDA)",
  "no graphics card reported": "보고된 그래픽카드 없음",

  // ---- usage page ----
  "Usage & costs — Sermon Translator": "사용량 및 비용 — 설교 번역기",
  "Estimated from list prices. Your Anthropic Console bill is the final word.": "정가 기준 예상치입니다. 실제 금액은 Anthropic 콘솔 청구서를 기준으로 하세요.",
  "Services recorded": "기록된 예배",
  "Total estimated cost": "총 예상 비용",
  "all recorded services": "기록된 모든 예배",
  "Average per service": "예배당 평균",
  "Cost per hour of preaching": "설교 1시간당 비용",
  "use this to compare models": "모델 비교에 사용하세요",
  "By translation model": "번역 모델별",
  "Services": "예배",
  "Requests": "요청 수",
  "Input tokens": "입력 토큰",
  "Cached reads": "캐시 읽기",
  "Output tokens": "출력 토큰",
  "Est. cost": "예상 비용",
  "Per hour": "시간당",
  "Date": "날짜",
  "Length": "길이",
  "Mode": "모드",
  "Lines": "줄 수",
  "Tokens in / out": "토큰 입력 / 출력",
  "no services yet": "아직 예배 없음",
  "No cloud translation used yet.": "아직 클라우드 번역을 사용하지 않았습니다.",
  "Nothing recorded yet. Usage is saved when a service is stopped.": "아직 기록이 없습니다. 예배를 정지할 때 사용량이 저장됩니다.",
  "Ollama (local)": "Ollama (로컬)",
  "Local translation (Ollama) and local speech recognition cost nothing per use, so Full Local services show $0. Output tokens include the model's internal reasoning, which is billed as output.":
    "로컬 번역(Ollama)과 로컬 음성 인식은 사용료가 없으므로 완전 로컬 예배는 $0로 표시됩니다. 출력 토큰에는 모델의 내부 추론이 포함되며, 출력으로 청구됩니다.",
};

// Text with inline markup (bold, code): translated as a whole so the Korean word order works.
const KO_HTML = {
  "Press <b>Start</b> and the translation will appear here.<br> Congregants can follow on their phones via the QR code in the panel on the right.":
    "<b>시작</b>을 누르면 이곳에 번역이 나타납니다.<br> 성도들은 오른쪽 패널의 QR 코드로 휴대폰에서 따라볼 수 있습니다.",
  "Add as a Browser Source in OBS (transparent background), or open full-screen on the projector with <code>?solid=1</code>.":
    "OBS에서 브라우저 소스로 추가하거나(투명 배경), 프로젝터에서 <code>?solid=1</code>을 붙여 전체 화면으로 여세요.",
  "<b>Used for:</b> translating Korean into English (and Japanese). Not needed in Full Local mode.":
    "<b>용도:</b> 한국어를 영어(및 일본어)로 번역합니다. 완전 로컬 모드에서는 필요 없습니다.",
  "<b>Used for:</b> turning the sermon audio into Korean text in the cloud, instead of on this computer. Only used in <b>Full Cloud</b> mode, and you need <b>one</b> of these two.":
    "<b>용도:</b> 설교 음성을 이 컴퓨터 대신 클라우드에서 한국어 텍스트로 바꿉니다. <b>완전 클라우드</b> 모드에서만 사용하며, 둘 중 <b>하나</b>만 있으면 됩니다.",
  "<b>Exact</b> terms are always output with exactly your spelling. Other terms are strong suggestions the translator follows. Changes apply the next time you press Start.":
    "<b>정확히</b>로 표시한 용어는 항상 입력한 철자 그대로 출력됩니다. 다른 용어는 번역기가 따르는 강한 권장 사항입니다. 변경 사항은 다음에 시작을 누를 때 적용됩니다.",
  "Each row tells the app how to translate a Korean term. Tick <b>Exact</b> to force that exact spelling every time. Terms near the top are also used as spelling hints for speech recognition, so keep your most important names first. Put people's names in the <b>People</b> tab.":
    "각 줄은 한국어 용어를 어떻게 번역할지 알려줍니다. <b>정확히</b>를 체크하면 매번 그 철자 그대로 출력합니다. 위쪽에 있는 용어는 음성 인식의 철자 힌트로도 쓰이므로, 가장 중요한 이름을 맨 위에 두세요. 사람 이름은 <b>사람</b> 탭에 넣으세요.",
  "One term per line: <code>Korean = English = Japanese</code>. Start a line with <code>!</code> for an exact replacement. People: <code>@ 성 / 이름 / 직분 = First / Last</code> (직분 optional). Lines starting with <code>#</code> are notes.":
    "한 줄에 용어 하나: <code>한국어 = 영어 = 일본어</code>. 줄을 <code>!</code>로 시작하면 정확히 바꾸기입니다. 사람: <code>@ 성 / 이름 / 직분 = First / Last</code> (직분은 선택). <code>#</code>으로 시작하는 줄은 메모입니다.",
  "Nothing is saved until you review the table and press <b>Save</b>.":
    "표를 확인하고 <b>저장</b>을 누르기 전까지는 아무것도 저장되지 않습니다.",
};

// Messages with changing parts. Captured parts that are themselves messages are translated too.
const PATTERNS = [
  [/^Error: ([\s\S]+)$/, (m) => `오류: ${t(m[1])}`],
  [/^⚠ ([\s\S]+)$/, (m) => `⚠ ${t(m[1])}`],
  [/^✗ ([\s\S]+)$/, (m) => `✗ ${t(m[1])}`],
  [/^Current mode: (.+?)\. ([\s\S]*)$/, (m) => `현재 모드: ${t(m[1])}. ${keysRest(m[2])}`],
  [/^Detected: (.+)\. Speech recognition will run on: (.+)\.$/,
    (m) => `감지됨: ${t(m[1])}. 음성 인식 실행 장치: ${t(m[2])}.`],
  [/^Saved to (.+)$/, (m) => `저장 위치: ${m[1]}`],
  [/^(.+) \(default\)$/, (m) => `${m[1]} (기본)`],
  [/^(\d+) screens detected\. The audience screen opens full-screen on the projector\. Press Esc on it to close\.$/,
    (m) => `화면 ${m[1]}개가 감지되었습니다. 청중 화면이 프로젝터에 전체 화면으로 열립니다. 닫으려면 그 화면에서 Esc를 누르세요.`],
  [/^([\d.]+)× \((keeping up|too slow)\)$/, (m) => `${m[1]}× ${t(`(${m[2]})`)}`],
  [/^([\d.]+)s behind · speech (\d+)ms · translate (\d+)ms · (.+)$/,
    (m) => `${m[1]}초 늦음 · 인식 ${m[2]}ms · 번역 ${m[3]}ms · ${m[4]}`],
  [/^(Hybrid|Full Cloud) mode needs an API key for (.+), and none is saved\. Add it in the API keys tab, or switch to Full Local mode \(no keys needed\)\.$/,
    (m) => `${t(m[1])} 모드에는 ${m[2].replace(" and ", ", ")} API 키가 필요한데 저장된 키가 없습니다. API 키 탭에서 추가하거나, 키가 필요 없는 완전 로컬 모드로 바꾸세요.`],
  [/^Full Cloud mode is set to use (\w+) for speech recognition, but no \1 key is saved \(API keys tab\)\.$/,
    (m) => `완전 클라우드 모드가 음성 인식에 ${m[1]}을(를) 쓰도록 설정되어 있지만 ${m[1]} 키가 저장되어 있지 않습니다(API 키 탭).`],
  [/^✓ Works: (.+) answered in (\d+) ms\.$/, (m) => `✓ 작동합니다: ${m[1]}이(가) ${m[2]}ms 만에 응답했습니다.`],
  [/^✓ Works \((\d+) ms\): ([\s\S]*)$/, (m) => `✓ 작동합니다 (${m[1]}ms): ${m[2]}`],
  [/^Speech recognition isn't working: ([\s\S]+)$/, (m) => `음성 인식이 작동하지 않습니다: ${t(m[1])}`],
  [/^Translation isn't working: ([\s\S]+)$/, (m) => `번역이 작동하지 않습니다: ${t(m[1])}`],
  [/^Sound is coming in, but no speech has been detected for 30 seconds\. (.+)$/,
    (m) => `${t("Sound is coming in, but no speech has been detected for 30 seconds.")} ${t(m[1])}`],
  [/^This computer is too slow for live speech recognition \((.+?)\): it takes ([\d.]+) s for every 1 s of speech, so captions fall further behind\. To fix: ([\s\S]+)\.$/,
    (m) => `이 컴퓨터는 실시간 음성 인식에 너무 느립니다(${m[1]}). 말 1초를 처리하는 데 ${m[2]}초가 걸려 자막이 점점 늦어집니다. 해결 방법: ${m[3].split("; ").map(t).join("; ")}.`],
  [/^Translation is falling behind \((\d+) lines waiting\) with (.+?)\. Offline translation on a laptop's processor is slow; Hybrid mode \(cloud translation\) keeps up much better\.$/,
    (m) => `번역이 밀리고 있습니다(${m[1]}줄 대기 중, ${m[2]}). 노트북 프로세서로 하는 오프라인 번역은 느립니다. 하이브리드 모드(클라우드 번역)가 훨씬 잘 따라갑니다.`],
  [/^Graphics-card speech recognition couldn't start \(([\s\S]+)\)\. Using the processor instead, which is slower\.$/,
    (m) => `그래픽카드 음성 인식을 시작하지 못했습니다(${t(m[1])}). 대신 더 느린 프로세서를 사용합니다.`],
  [/^Loading speech model (\S+) on the graphics card…$/, (m) => `그래픽카드에서 음성 모델 ${m[1]} 불러오는 중…`],
  [/^Loading speech model (\S+) on (\w+) \(first run downloads ~1\.5 GB\)…$/,
    (m) => `${m[2]}에서 음성 모델 ${m[1]} 불러오는 중 (처음에는 약 1.5GB를 다운로드합니다)…`],
  [/^Downloading\/loading speech model (\S+) \(first run downloads ~1\.5 GB\)…$/,
    (m) => `음성 모델 ${m[1]} 다운로드/불러오는 중 (처음에는 약 1.5GB를 다운로드합니다)…`],
  [/^Downloading speech recognition model \(about ([\d.]+) GB\)…(.*)$/, (m) => `음성 인식 모델 다운로드 중 (약 ${m[1]}GB)…${m[2]}`],
  [/^Downloading translation model (\S+) \(about 4\.7 GB\)…(.*)$/, (m) => `번역 모델 ${m[1]} 다운로드 중 (약 4.7GB)…${m[2]}`],
  [/^(Downloading Ollama \(offline translation engine\)…|Starting…) (\d+%)$/, (m) => `${t(m[1])} ${m[2]}`],
  [/^Could not open audio input: ([\s\S]+)$/, (m) => `오디오 입력을 열 수 없습니다: ${m[1]}`],
  [/^The graphics-card speech engine stopped while starting\. Details: (.+)$/, (m) => `그래픽카드 음성 엔진이 시작 중에 멈췄습니다. 자세한 내용: ${m[1]}`],
  [/^Ollama on the drive stopped immediately \(see (.+)\)\.$/, (m) => `드라이브의 Ollama가 바로 멈췄습니다(${m[1]} 참고).`],
  [/^Ollama couldn't download (\S+): ([\s\S]+)$/, (m) => `Ollama가 ${m[1]}을(를) 다운로드하지 못했습니다: ${m[2]}`],
  [/^That file couldn't be run as Ollama \(([\s\S]+)\)\.$/, (m) => `그 파일을 Ollama로 실행할 수 없습니다(${m[1]}).`],
  [/^The translation model (\S+) isn't downloaded yet\. Press Start to download it\.$/,
    (m) => `번역 모델 ${m[1]}이(가) 아직 다운로드되지 않았습니다. 시작을 눌러 다운로드하세요.`],
  [/^The translation model (\S+) isn't on this drive yet\. Use Settings → Portable mode → Prepare this drive\.$/,
    (m) => `번역 모델 ${m[1]}이(가) 아직 이 드라이브에 없습니다. 설정 → 휴대용 모드 → 이 드라이브 준비를 사용하세요.`],
  [/^Ollama is not running\. Install it from ollama\.com and start it, then run: +ollama pull (\S+)$/,
    (m) => `Ollama가 실행되고 있지 않습니다. ollama.com에서 설치하고 실행한 뒤 다음을 실행하세요: ollama pull ${m[1]}`],
  [/^Ollama model '(\S+)' is not installed\. Run: +ollama pull (\S+)$/,
    (m) => `Ollama 모델 '${m[1]}'이(가) 설치되지 않았습니다. 다음을 실행하세요: ollama pull ${m[2]}`],
  [/^ElevenLabs says this API key isn't allowed to use Speech to Text\.[\s\S]*\((.*)\)$/,
    (m) => `ElevenLabs에서 이 API 키는 Speech to Text를 쓸 수 없다고 합니다. elevenlabs.io → Developers → API keys에서 키를 편집해 Speech to Text를 "Access"로 바꾸거나(또는 새 키를 만들어) API 키 탭에 붙여넣으세요. (${m[1]})`],
  [/^ElevenLabs rejected the API key: check it in the API keys tab\. \((.*)\)$/, (m) => `ElevenLabs가 API 키를 거부했습니다. API 키 탭에서 확인하세요. (${m[1]})`],
  [/^ElevenLabs refused because of your plan or credits: check your ElevenLabs subscription\. \((.*)\)$/,
    (m) => `요금제나 크레딧 문제로 ElevenLabs가 거부했습니다. ElevenLabs 구독을 확인하세요. (${m[1]})`],
  [/^ElevenLabs doesn't accept the model "(.+?)" any more\.[\s\S]*\((.*)\)$/,
    (m) => `ElevenLabs가 더 이상 "${m[1]}" 모델을 받지 않습니다. API 키 탭의 ElevenLabs 모델에 "scribe_v3" 또는 "scribe_v1"을 입력해 보세요. (${m[2]})`],
  [/^ElevenLabs is rate-limiting requests \(too many at once or plan limit\)\. \((.*)\)$/,
    (m) => `ElevenLabs가 요청을 제한하고 있습니다(동시 요청이 많거나 요금제 한도). (${m[1]})`],
  [/^ElevenLabs error (\d+): ([\s\S]*)$/, (m) => `ElevenLabs 오류 ${m[1]}: ${m[2]}`],
  [/^Using Ollama at (.+)$/, (m) => `사용할 Ollama: ${m[1]}`],
  // portable mode
  [/^Store everything \(settings, glossary, API key, transcripts, speech model and offline translation\) in a folder next to the app, so you can run it from a USB drive on any (Mac|PC)\. Currently: (.+)$/,
    (m) => `모든 것(설정, 용어집, API 키, 기록, 음성 모델, 오프라인 번역)을 앱 옆 폴더에 저장해 어느 ${m[1]}에서나 USB 드라이브로 실행할 수 있게 합니다. 현재 위치: ${m[2]}`],
  [/^On\. Everything is stored in (.+)$/, (m) => `켜짐. 모든 것이 다음 위치에 저장됩니다: ${m[1]}`],
  [/^Speech model \((.+)\) for (\S+)(: not downloaded yet)?$/, (m) => `${m[2]}용 음성 모델(${m[1]})${m[3] ? ": 아직 다운로드 안 됨" : ""}`],
  [/^Offline translation program \(Ollama\) for (\S+)(: not downloaded yet)?$/, (m) => `${m[1]}용 오프라인 번역 프로그램(Ollama)${m[2] ? ": 아직 다운로드 안 됨" : ""}`],
  [/^Translation model (\S+)(: not downloaded yet)?$/, (m) => `번역 모델 ${m[1]}${m[2] ? ": 아직 다운로드 안 됨" : ""}`],
  [/^Drive: (.+?), (\S+ \S+) free(, about (\S+ \S+) needed to finish)?(.*)$/,
    (m) => `드라이브: ${m[1] === "unknown format" ? "알 수 없는 형식" : m[1]}, 남은 공간 ${m[2]}${m[3] ? `, 완료하려면 약 ${m[4]} 필요` : ""}${m[5] ? " " + t(m[5].trim()) : ""}`],
  [/^Turn on portable mode\? Your settings and glossary are copied next to the app(, including your API key\.)?(\.)? You'll need to restart the app\.$/,
    (m) => `휴대용 모드를 켤까요? 설정과 용어집${m[1] ? ", API 키" : ""}가 앱 옆으로 복사됩니다. 앱을 다시 시작해야 합니다.`],
  [/^Portable mode is on\. Close Sermon Translator and open it again\.\n\nData folder: (.+)$/,
    (m) => `휴대용 모드가 켜졌습니다. 설교 번역기를 닫고 다시 여세요.\n\n데이터 폴더: ${m[1]}`],
  // glossary
  [/^(\d+) terms · (\d+) exact · (\d+) people(.*)$/, (m) => `용어 ${m[1]}개 · 정확히 ${m[2]}개 · 사람 ${m[3]}명${glossRest(m[4])}`],
  [/^(\d+) terms · (\d+) exact(.*)$/, (m) => `용어 ${m[1]}개 · 정확히 ${m[2]}개${glossRest(m[3])}`],
  [/^(\d+) terms, (\d+) exact, (\d+) people\.$/, (m) => `용어 ${m[1]}개, 정확히 ${m[2]}개, 사람 ${m[3]}명.`],
  [/^(\d+) terms, (\d+) exact\.$/, (m) => `용어 ${m[1]}개, 정확히 ${m[2]}개.`],
  [/^Same name as row (.+)$/, (m) => `${m[1]}번 줄과 이름이 같습니다`],
  [/^Delete person (\d+)$/, (m) => `${m[1]}번 사람 삭제`],
  [/^(Korean last name|Korean first name|Title|English first name|English last name), row (\d+)$/,
    (m) => `${{ "Korean last name": "한국어 성", "Korean first name": "한국어 이름", "Title": "직분",
                "English first name": "영어 이름", "English last name": "영어 성" }[m[1]]}, ${m[2]}번 줄`],
  [/^(.+) → (.+) · (.+): add it to Terms for “Pastor …”$/, (m) => `${m[1]} → ${m[2]} · ${m[3]}: “Pastor …”로 표시하려면 용어에 추가하세요`],
  [/^Saved ✓ (\d+) terms, (\d+) people\. Applies the next time you press Start\.$/,
    (m) => `저장됨 ✓ 용어 ${m[1]}개, 사람 ${m[2]}명. 다음에 시작을 누를 때 적용됩니다.`],
  [/^Same Korean as row (.+)$/, (m) => `${m[1]}번 줄과 한국어가 같습니다`],
  [/^(Korean|English|Japanese), row (\d+)$/, (m) => `${t(m[1])}, ${m[2]}번 줄`],
  [/^Exact replacement, row (\d+)$/, (m) => `정확히 바꾸기, ${m[1]}번 줄`],
  [/^Delete row (\d+)(.*)$/, (m) => `${m[1]}번 줄 삭제${m[2]}`],
  [/^Saved ✓ (\d+) terms\. Applies the next time you press Start\.$/, (m) => `저장됨 ✓ 용어 ${m[1]}개. 다음에 시작을 누를 때 적용됩니다.`],
  [/^Could not read that file: ([\s\S]+)$/, (m) => `파일을 읽을 수 없습니다: ${m[1]}`],
  [/^(\d+) terms? in the file \((\d+) exact\)$/, (m) => `파일의 용어 ${m[1]}개 (정확히 ${m[2]}개)`],
  [/^(\d+) new$/, (m) => `새 용어 ${m[1]}개`],
  [/^(\d+) will update a term you already have$/, (m) => `기존 용어 ${m[1]}개가 업데이트됩니다`],
  [/^(\d+) already identical$/, (m) => `${m[1]}개는 이미 같습니다`],
  [/^(\d+) rows? skipped$/, (m) => `${m[1]}줄 건너뜀`],
  [/^Line (\d+): ([\s\S]+)$/, (m) => `${m[1]}번째 줄: ${t(m[2])}`],
  [/^English is empty for “(.+)”$/, (m) => `“${m[1]}”의 영어가 비어 있습니다`],
  [/^“(.+)” already appears on line (\d+)$/, (m) => `“${m[1]}”은(는) 이미 ${m[2]}번째 줄에 있습니다`],
  [/^Imported: (\d+) added, (\d+) updated\. Review the highlighted rows, then Save\.$/,
    (m) => `가져옴: ${m[1]}개 추가, ${m[2]}개 업데이트. 강조된 줄을 확인한 뒤 저장하세요.`],
  [/^Replace all (\d+) current terms with the (\d+) terms from the file\?$/,
    (m) => `현재 용어 ${m[1]}개를 모두 파일의 용어 ${m[2]}개로 바꿀까요?`],
  [/^Replaced with (\d+) terms from the file\. Review, then Save\.$/, (m) => `파일의 용어 ${m[1]}개로 바꿨습니다. 확인한 뒤 저장하세요.`],
  [/^Exported to (.+)$/, (m) => `내보낸 위치: ${m[1]}`],
  // before Start
  [/^Ollama was found, but the translation model (\S+) isn't downloaded yet\.$/,
    (m) => `Ollama를 찾았지만 번역 모델 ${m[1]}이(가) 아직 다운로드되지 않았습니다.`],
  [/^The speech recognition model (also )?needs to be downloaded once \(about (.+)\)\. After that it starts in seconds\.$/,
    (m) => `음성 인식 모델${m[1] ? "도" : "은"} 한 번 다운로드해야 합니다(약 ${m[2]}). 그 후에는 몇 초 만에 시작됩니다.`],
  [/^(.+): about (\S+ \S+)$/, (m) => `${m[1].split(" + ").map(t).join(" + ")}: 약 ${m[2]}`],
  // usage page
  [/^Estimated from list prices as of (.+)\. Your Anthropic Console bill is the final word\.$/,
    (m) => `${m[1]} 기준 정가로 계산한 예상치입니다. 실제 금액은 Anthropic 콘솔 청구서를 기준으로 하세요.`],
  [/^([\d.]+) hours of translation$/, (m) => `번역 ${m[1]}시간`],
  [/^over (\d+) services?$/, (m) => `예배 ${m[1]}회 기준`],
  [/^(\d+) words$/, (m) => `${m[1]}단어`],
  [/^([\d.]+) s$/, (m) => `${m[1]}초`],
  [/^(\d+) min$/, (m) => `${m[1]}분`],
  [/^(\d+)h (\d+)m$/, (m) => `${m[1]}시간 ${m[2]}분`],
  [/^(.+) \(\+(\d+) offline\)$/, (m) => `${m[1]} (+오프라인 ${m[2]}줄)`],
];

function keysRest(s) {
  let m;
  if ((m = s.match(/^All needed keys are saved \((.+)\)\. ✓(.*)$/))) return `필요한 키가 모두 저장되어 있습니다(${m[1]}). ✓${asrNote(m[2])}`;
  if ((m = s.match(/^Still needed: (.+?)\.(.*)$/))) return `아직 필요한 키: ${m[1].replace(" and ", ", ")}.${asrNote(m[2])}`;
  if ((m = s.match(/^(No API keys needed: everything runs on this computer\.)(.*)$/))) return t(m[1]) + asrNote(m[2]);
  return s;
}
const asrNote = (s) => s.replace(/ Speech recognition: (\w+)\./, " 음성 인식: $1.");
function glossRest(s) {
  const m = s.match(/^ · (\d+) rows? needs? fixing(.*)$/);
  return m ? ` · 고쳐야 할 줄 ${m[1]}개${t(m[2])}` : t(s);
}

const norm = (s) => s.replace(/\s+/g, " ").trim();

/** Translate one message (English in, Korean out when Korean is on). Unknown text is returned as is. */
export function t(s) {
  if (!korean || typeof s !== "string" || !s.trim()) return s;
  const key = norm(s);
  if (KO[key] !== undefined) return KO[key];
  for (const [re, fn] of PATTERNS) {
    const m = key.match(re) || s.match(re);
    if (m) return fn(m);
  }
  return s;
}

// ---- which language ----
const root = document.documentElement;
const chosen = root.dataset.uiLang || "auto";
export const lang = chosen === "auto"
  ? ((navigator.languages || [navigator.language]).some((l) => /^ko\b/i.test(l || "")) ? "ko" : "en")
  : chosen;
const korean = lang === "ko";

/** Switch language: saved in settings, then the page reloads in the new language. */
export async function setLanguage(next) {
  await fetch("/api/ui-language", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ui_language: next }),
  });
  location.reload();
}

// ---- translating the page ----
const SKIP_TAGS = new Set(["SCRIPT", "STYLE", "TEXTAREA", "CODE"]);
const INLINE_ONLY = /^(?:[^<]|<\/?(?:b|code|br|i|em|strong)>)*$/;
const ATTRS = ["title", "placeholder", "aria-label", "alt"];

function skipped(node) {
  const e = node.nodeType === 1 ? node : node.parentElement;
  return !e || SKIP_TAGS.has(e.tagName) || e.closest("[data-no-i18n]") !== null;
}

function translateText(node) {
  if (skipped(node)) return;
  const v = node.data;
  if (!/[A-Za-z]/.test(v)) return;
  const out = t(v);
  if (out !== v) {
    const lead = v.match(/^\s*/)[0], trail = v.match(/\s*$/)[0];
    node.data = lead + out.trim() + trail;
  }
}

function translateAttrs(e) {
  for (const a of ATTRS) {
    const v = e.getAttribute(a);
    if (v && /[A-Za-z]/.test(v)) {
      const out = t(v);
      if (out !== v) e.setAttribute(a, out);
    }
  }
}

function translateTree(rootNode) {
  if (rootNode.nodeType === 3) return translateText(rootNode);
  if (rootNode.nodeType !== 1 || skipped(rootNode)) return;
  const walker = document.createTreeWalker(rootNode, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
  for (let n = walker.currentNode; n; ) {
    if (n.nodeType === 1) {
      if (skipped(n)) { n = nextOutside(walker); continue; }
      translateAttrs(n);
      if (n.children.length) {
        const html = norm(n.innerHTML);
        if (KO_HTML[html] !== undefined && INLINE_ONLY.test(html)) {
          n.innerHTML = KO_HTML[html];
          n = nextOutside(walker);
          continue;
        }
      }
    } else {
      translateText(n);
    }
    n = walker.nextNode();
  }
}

function nextOutside(walker) {
  let n = walker.currentNode;
  while (n) {
    const sib = walker.nextSibling();
    if (sib) return sib;
    n = walker.parentNode();
    if (n === null) return null;
  }
  return null;
}

if (korean) {
  root.lang = "ko";
  document.title = t(document.title);
  const run = () => translateTree(document.body);
  if (document.body) run(); else document.addEventListener("DOMContentLoaded", run);

  // Text set later by the other scripts (status, warnings, test results, dialogs, lists).
  new MutationObserver((records) => {
    for (const r of records) {
      if (r.type === "characterData") translateText(r.target);
      else if (r.type === "attributes") { if (!skipped(r.target)) translateAttrs(r.target); }
      else {
        r.addedNodes.forEach(translateTree);
        // A small element's markup was replaced as a whole (e.g. text with <b> set via innerHTML).
        const e = r.target;
        if (e.nodeType === 1 && e.childNodes.length < 12 && !skipped(e) && KO_HTML[norm(e.innerHTML)] !== undefined) {
          e.innerHTML = KO_HTML[norm(e.innerHTML)];
        }
      }
    }
  }).observe(root, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTRS });

  // Pop-up questions and messages (confirm / alert / prompt).
  for (const name of ["alert", "confirm", "prompt"]) {
    const orig = window[name].bind(window);
    window[name] = (msg, ...rest) => orig(t(String(msg ?? "")), ...rest);
  }
}
