# Topic filter. Edit freely. One topic per block:
#   [topic] guide sections it covers
#   words: words or phrases that point to it (a * at the end matches any ending)
#   ext: file endings that point to it
# Topics marked "special" are hidden unless something points to them. The others are always possible.

[files] Moving around, Finding files, Files and folders
words: launch* start* take bring pull get give fetch put store save* keep app apps website browser finder count* many much how\ many everything anything something stuff file* folder* director* path desktop downloads documents home here inside subfolder* big* large* small* heav* size* space hog* old* new* recent* newest oldest latest find locate search where look* lost list show see open go jump cd enter move* shift* copy copies duplicate* clone* rename* name* delete* remove* trash bin throw* rid erase wipe make create* new empty hidden permission* executable read-only lock* unlock* link* shortcut symlink alias sync* mirror backup back* organi* tidy clean* sort* type* kind extension* dmg installer* owner modified changed touched history command* manual path variable*

[text] Reading text, Writing and editing text
words: text line* word* character* letter* paragraph* content* inside read print show say* see mention* contain* first last top bottom head tail start end middle write* wrote put add append* note* jot type* insert* replace* swap* change* edit* substitut* fix typo* delete* remove* empty blank clear* uppercase lowercase capital* case sort* shuffle* reverse* duplicate* unique dedupe join* merge* combine* compare* diff* difference* match* count* how\ many how\ long follow watch live error* log* search* grep email* link* url* hex binary string* wrap number* comma* spaces tab* encoding ending* convert* word\ document html list todo shopping
ext: txt md log rtf doc docx html xml yaml yml conf ini env js ts py java go rs sh css

[data] CSV, JSON and logs
special
words: csv json spreadsheet* excel table* column* row* field* key* value* sum total* average* mean add\ up highest lowest max* min* filter* record* log* request* ip\ address* plist cost price* amount* sales budget* data dataset pretty minify tsv header* count* unique most\ common group*
ext: csv json tsv plist log xlsx jsonl

[archives] Zip and archives
special
words: zip* unzip* compress* decompress* uncompress* archive* extract* unpack* pack* tar tarball gz gzip gunzip bz2 xz 7z rar bundle* back* password shrink smaller
ext: zip tar gz tgz bz2 xz 7z rar

[git] Git: everyday, Git: branches, Git: remotes, Git: undo and rescue, GitHub
special in-repo
words: git github gitlab bitbucket repo* commit* branch* push* pull* merge* rebase* stash* checkout check\ out clone* fork* remote* origin upstream main master staged stage* unstage* tag* blame cherry* conflict* reflog head revert* untracked tracked gitignore ignore* pr prs issue* workflow* action* release* diff patch squash amend fetch* codebase version\ control wip hotfix feature

[processes] Processes and memory
words: process* program* app apps application* running run* cpu memory ram slow* lag* fan* hot heat* freez* frozen stuck hang* hung unresponsive not\ responding crash* kill* quit* close* stop* force end terminate port* using use* eating hogging busy load background job* pid task* activity monitor finder dock restart* relaunch sleep* awake timer every

[mac] Mac system, Mac settings, clipboard and sound
words: mac macbook macos computer laptop machine system battery charg* power plug* disk storage space free full drive* usb bluetooth display* screen* monitor* resolution version update* upgrade* model chip processor core* memory ram serial uptime on restart* reboot* shut* turn* off sleep* awake lock* date day time calendar clock timer remind* alarm install* app apps user* username name login account* time\ machine backup* snapshot* spotlight service* agent* daemon* startup launch* cron schedul* dark light mode appearance theme wallpaper volume sound mute* unmute* loud* quiet* speak say notif* clipboard paste* copy screenshot* record* dock finder hidden extension* setting* preference* keyboard key calculate* math* cache* xcode warranty hostname

[media] Images, video and pdf
special
words: image* photo* picture* pic pics jpg jpeg png heic gif webp tiff svg video* movie* clip* film* mp4 mov mkv avi audio song* music sound* mp3 m4a wav flac resize* rotate* crop* convert* pixel* resolution trim* cut* compress* frame* thumbnail* pdf ffmpeg record* play* length duration
ext: jpg jpeg png heic gif webp tiff svg mp4 mov mkv avi m4v webm mp3 m4a wav flac aac pdf

[network] Network
special
words: network* internet online offline wifi wi-fi wireless ethernet router gateway ip dns domain* host* site* website* web url* link* ping* reach* connect* connection* speed* slow fast download* upload* curl wget http* https api request* post header* port* server* serve* local\ address public\ address mac\ address traceroute route latency lan vpn certificate* ssl tls whois up down load*
ext: com org net io dev app ai

[security] SSH and security
special
words: ssh scp sftp server* remote* login key* keygen passphrase password* secret* encrypt* decrypt* secure* security safe* hash* checksum* sha* md5 verify* verif* signature* sign* signed firewall filevault gatekeeper quarantine sip integrity certificate* token* random uuid base64 encode* decode* tunnel* permission* authori*
ext: pem pub key

[homebrew] Homebrew
special
words: brew homebrew install* uninstall* reinstall* package* formula* cask* upgrade* update* outdated tap taps brewfile depend* tool* software cellar leaves autoremove

[docker] Docker
special
words: docker container* image* dockerfile compose volume* registry daemon podman colima prune*

[kubernetes] Kubernetes
special
words: kubectl kubernetes k8s kube* pod* cluster* node* deployment* deploy* namespace* helm rollout* replica* service* ingress configmap* manifest* yaml scale* crashloop* eks gke aks minikube

[cloud] AWS and Terraform
special
words: aws s3 ec2 bucket* instance* iam lambda cloud* cloudwatch region* terraform tf tfstate infrastructure infra provision* destroy* apply plan state vpc rds

[code] Python, Node, Java, Go and Rust
special
words: python* pip pip3 venv virtualenv virtual\ environment conda node nodejs npm npx nvm yarn pnpm bun java jdk jre jvm sdkman maven mvn gradle kotlin scala spring go golang rust cargo crate* ruby gem script* package* module* depend* requirement* test* build* compile* project* lint* run* version* install* global
ext: py js ts java go rs jar gradle toml

[ai] Local AI models
special
words: ollama model* llm* ai gpt llama* qwen* mistral gemma* deepseek phi* chat* embed* hugging* mlx

[mine] My own commands
words: *
