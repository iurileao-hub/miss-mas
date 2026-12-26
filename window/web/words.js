// Every word of the interface, in both languages. What people said or wrote is never translated.
const WORDS = {
  pt: {
    open_round: "Abrir uma rodada",
    make_guess: "Dar meu palpite",
    send_again: "Gravar de novo",
    send: "Enviar",
    sending: "Enviando…",
    cancel: "Cancelar",
    back: "Voltar para a árvore",
    open_title: "Uma pista e uma história",
    clue: "A pista",
    add_photo: "Escolher uma foto",
    question: "Uma pergunta, se quiser",
    story: "A história de verdade",
    story_hint: (p) => `${p.name} só vai ouvir em ${p.day}. Até lá, vê só a pista.`,
    story_hint_behalf: (p) => `Anexe o áudio que ${p.name} mandou, sem ouvir antes.`,
    on_behalf: "Estou enviando pela outra pessoa",
    on_behalf_hint: "Use a foto e o áudio que você recebeu na conversa. Não ouça o áudio: o palpite vai ser seu.",
    record: "Gravar",
    stop: (p) => `Parar (${p.left})`,
    record_again: "Gravar de novo",
    attach_voice: "Anexar um áudio pronto",
    write_instead: "Prefiro escrever",
    guess_title: (p) => `O que ${p.name} está escondendo?`,
    guess_legend: "Seu palpite",
    guess_hint: "Diga o que você acha que aconteceu. É uma chance só.",
    again_title: "A gravação não deu para entender",
    again_legend_story: "Conte a história de novo",
    again_legend_guess: "Dê seu palpite de novo",
    again_hint: "Um lugar mais quieto ajuda.",
    call: (p) => `Ligar para ${p.name}`,
    take_down: "Tirar da árvore",
    put_back: "Pendurar de novo",
    taken_down: "Fora da árvore",
    waiting_guess: (p) => `Esperando o palpite de ${p.name}.`,
    your_guess: (p) => `${p.name} deixou uma pista para você.`,
    waiting_again: (p) => `Esperando ${p.name} gravar de novo.`,
    your_again: "Uma gravação sua precisa ser refeita.",
    making: (p) => (p.n > 1 ? `A oficina está fazendo ${p.n} bolas. Aparecem de manhã.` : "A oficina está fazendo uma bola. Aparece de manhã."),
    empty: "A árvore está vazia. A primeira bola começa com uma pista.",
    suggest: (p) => `Que tal ${p.name} abrir a próxima?`,
    sample: "Árvore de exemplo. As pessoas e as histórias são inventadas.",
    unknown_link: "Este link não vale mais. Peça um novo a quem enviou.",
    ornament_label: "Bola de Natal",
    present_label: "Presente fechado",
    making_label: "Na oficina",
    no_microphone: "O microfone não abriu. Libere o acesso no navegador, anexe um áudio ou escreva.",
    offline: "Não foi possível enviar. Confira a internet e tente de novo; nada se perdeu.",
    clue_missing: "Falta a pista: uma foto, uma pergunta, ou as duas.",
    voice_or_text: "Falta gravar ou escrever.",
    on_behalf_needs_voice: "Pela outra pessoa, só vale áudio: quem cola o texto já leu a história.",
    photo_too_big: "Esta foto é grande demais. Escolha outra.",
    photo_unreadable: "Este arquivo não abriu como foto. Escolha outro.",
    voice_too_long: "Este áudio é grande demais. O limite é de 3 minutos para a história e 1 para o palpite.",
    voice_unreadable: "Este arquivo não abriu como áudio. Escolha outro.",
    text_too_long: "O texto passou de 2.000 letras.",
    question_too_long: "A pergunta passou de 140 letras.",
    too_many: "Já foram 5 rodadas hoje. Amanhã tem mais.",
    not_allowed: "Isto já foi respondido. Atualize a página.",
    failed: "Algo falhou aqui. Tente de novo em um minuto.",
  },
  en: {
    open_round: "Open a round",
    make_guess: "Make my guess",
    send_again: "Record it again",
    send: "Send",
    sending: "Sending…",
    cancel: "Cancel",
    back: "Back to the tree",
    open_title: "A clue and a story",
    clue: "The clue",
    add_photo: "Choose a photo",
    question: "A question, if you like",
    story: "The true story",
    story_hint: (p) => `${p.name} hears it only on ${p.day}. Until then, just the clue.`,
    story_hint_behalf: (p) => `Attach the voice message ${p.name} sent, without listening first.`,
    on_behalf: "I'm sending this for the other person",
    on_behalf_hint: "Use the photo and the voice message you got in the chat. Don't listen to it: the guess will be yours.",
    record: "Record",
    stop: (p) => `Stop (${p.left})`,
    record_again: "Record again",
    attach_voice: "Attach a voice message",
    write_instead: "I'd rather write",
    guess_title: (p) => `What is ${p.name} hiding?`,
    guess_legend: "Your guess",
    guess_hint: "Say what you think happened. You get one try.",
    again_title: "We couldn't make out the recording",
    again_legend_story: "Tell the story again",
    again_legend_guess: "Make your guess again",
    again_hint: "Somewhere quieter helps.",
    call: (p) => `Call ${p.name}`,
    take_down: "Take it down",
    put_back: "Hang it back",
    taken_down: "Off the tree",
    waiting_guess: (p) => `Waiting for ${p.name}'s guess.`,
    your_guess: (p) => `${p.name} left you a clue.`,
    waiting_again: (p) => `Waiting for ${p.name} to record again.`,
    your_again: "One of your recordings has to be made again.",
    making: (p) => (p.n > 1 ? `The workshop is making ${p.n} ornaments. They appear in the morning.` : "The workshop is making an ornament. It appears in the morning."),
    empty: "The tree is bare. The first ornament starts with a clue.",
    suggest: (p) => `How about ${p.name} opens the next one?`,
    sample: "Sample tree. The people and the stories are invented.",
    unknown_link: "This link no longer works. Ask whoever sent it for a new one.",
    ornament_label: "Ornament",
    present_label: "Wrapped present",
    making_label: "In the workshop",
    no_microphone: "The microphone didn't open. Allow it in the browser, attach a recording, or write.",
    offline: "It couldn't be sent. Check your connection and try again; nothing was lost.",
    clue_missing: "The clue is missing: a photo, a question, or both.",
    voice_or_text: "Record it or write it first.",
    on_behalf_needs_voice: "For the other person, only a recording works: whoever pastes the text has read the story.",
    photo_too_big: "This photo is too big. Choose another.",
    photo_unreadable: "This file didn't open as a photo. Choose another.",
    voice_too_long: "This recording is too big. The limit is 3 minutes for a story and 1 for a guess.",
    voice_unreadable: "This file didn't open as a recording. Choose another.",
    text_too_long: "The text is over 2,000 characters.",
    question_too_long: "The question is over 140 characters.",
    too_many: "That's 5 rounds today. More tomorrow.",
    not_allowed: "This was already answered. Reload the page.",
    failed: "Something failed here. Try again in a minute.",
  },
};

const saved = localStorage.getItem("language");
export let lang = saved || (navigator.language.startsWith("pt") ? "pt" : "en");
const listeners = [];

export function t(key, values = {}) {
  const word = WORDS[lang][key] ?? WORDS[lang].failed;
  return typeof word === "function" ? word(values) : word;
}

/** The language of a private link counts only until the person uses the switch. */
export function suggestLanguage(spoken) {
  if (!localStorage.getItem("language")) apply(spoken.startsWith("pt") ? "pt" : "en");
}

export function onLanguage(listener) {
  listeners.push(listener);
}

function apply(next) {
  lang = next;
  document.documentElement.lang = lang === "pt" ? "pt-BR" : "en";
  for (const element of document.querySelectorAll("[data-t]")) element.textContent = t(element.dataset.t);
  for (const button of document.querySelectorAll("[data-lang]")) button.setAttribute("aria-pressed", button.dataset.lang === lang);
  for (const listener of listeners) listener();
}

export function startLanguages() {
  for (const button of document.querySelectorAll("[data-lang]")) {
    button.addEventListener("click", () => {
      localStorage.setItem("language", button.dataset.lang);
      apply(button.dataset.lang);
    });
  }
  apply(lang);
}
