// Every word of the interface, in both languages. What people said or wrote is never translated.
const WORDS = {
  pt: {
    tell: "Contar uma história",
    tell_first: (p) => `Deixe uma pista para ${p.name}.`,
    tell_waiting: (p) => `${p.name} ainda não palpitou na sua. Quer contar outra?`,
    tell_draft: "Continue a que você começou.",
    guess: "Dar meu palpite",
    guess_one: (p) => `${p.name} deixou uma pista para você.`,
    guess_many: (p) => `${p.name} deixou ${p.n} pistas para você.`,
    guess_none: (p) => `Nenhuma pista agora. A próxima de ${p.name} aparece aqui.`,
    again: "Gravar de novo",
    again_story: "Uma história sua não deu para entender.",
    again_guess: "Um palpite seu não deu para entender.",
    told: (p) => `História lacrada. ${p.name} já pode palpitar.`,
    told_behalf: (p) => `História de ${p.name} lacrada. Agora é a sua vez de palpitar.`,
    guessed: "Palpite enviado. A bola aparece de manhã.",
    sent_again: "Recebido. A bola aparece de manhã.",
    present_theirs: (p) => `${p.name} ainda não palpitou nesta.`,
    present_again: (p) => `${p.name} precisa gravar esta de novo.`,
    present_making: "A oficina está fazendo esta bola. Ela aparece de manhã.",
    new_label: "Bola nova",
    tell_title: (p) => `Uma história para ${p.name}`,
    tell_title_behalf: (p) => `Uma história de ${p.name}`,
    clue_legend: (p) => `O que ${p.name} vê agora`,
    clue_legend_behalf: (p) => `A foto que ${p.name} mandou`,
    add_photo: "Escolher uma foto",
    change_photo: "Trocar a foto",
    question: "E uma pergunta, se quiser",
    story_legend: (p) => `O que ${p.name} só ouve em ${p.day}`,
    story_legend_behalf: (p) => `O áudio que ${p.name} mandou`,
    story_hint: "Conte o que aconteceu de verdade.",
    story_hint_behalf: "Anexe sem ouvir: o palpite vai ser seu.",
    behalf: (p) => `Recebi a foto e o áudio de ${p.name} no celular e estou enviando.`,
    close: "Fechar",
    send: "Enviar",
    sending: "Enviando…",
    back: "Voltar para a árvore",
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
    opened: "As vozes chegaram. Toque numa bola para ouvir.",
    listen: "Ouvir",
    read: "Ler o que aconteceu",
    listen_stop: "Parar",
    listen_whole: "Ouvir a história inteira",
    listen_again: "Ouvir de novo",
    said_guess: (p) => `O palpite de ${p.name}`,
    said_story: (p) => `O que aconteceu, por ${p.name}`,
    voice_failed: "O som não abriu. Confira a internet e toque de novo.",
    take_down: "Tirar da árvore",
    put_back: "Pendurar de novo",
    taken_down: "Fora da árvore",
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
    tell: "Tell a story",
    tell_first: (p) => `Leave ${p.name} a clue.`,
    tell_waiting: (p) => `${p.name} hasn't guessed yours yet. Tell another?`,
    tell_draft: "Pick up the one you started.",
    guess: "Make my guess",
    guess_one: (p) => `${p.name} left you a clue.`,
    guess_many: (p) => `${p.name} left you ${p.n} clues.`,
    guess_none: (p) => `No clue right now. The next one from ${p.name} shows up here.`,
    again: "Record it again",
    again_story: "We couldn't make out one of your stories.",
    again_guess: "We couldn't make out one of your guesses.",
    told: (p) => `Story sealed. ${p.name} can guess now.`,
    told_behalf: (p) => `${p.name}'s story is sealed. Now it's your turn to guess.`,
    guessed: "Guess sent. The ornament appears in the morning.",
    sent_again: "Got it. The ornament appears in the morning.",
    present_theirs: (p) => `${p.name} hasn't guessed this one yet.`,
    present_again: (p) => `${p.name} has to record this one again.`,
    present_making: "The workshop is making this ornament. It appears in the morning.",
    new_label: "New ornament",
    tell_title: (p) => `A story for ${p.name}`,
    tell_title_behalf: (p) => `A story from ${p.name}`,
    clue_legend: (p) => `What ${p.name} sees now`,
    clue_legend_behalf: (p) => `The photo ${p.name} sent`,
    add_photo: "Choose a photo",
    change_photo: "Change the photo",
    question: "And a question, if you like",
    story_legend: (p) => `What ${p.name} hears only on ${p.day}`,
    story_legend_behalf: (p) => `The voice message ${p.name} sent`,
    story_hint: "Tell what really happened.",
    story_hint_behalf: "Attach it without listening: the guess will be yours.",
    behalf: (p) => `I got the photo and the voice message from ${p.name} on my phone, and I'm sending them.`,
    close: "Close",
    send: "Send",
    sending: "Sending…",
    back: "Back to the tree",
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
    opened: "The voices are here. Tap an ornament to listen.",
    listen: "Listen",
    read: "Read what happened",
    listen_stop: "Stop",
    listen_whole: "Hear the whole story",
    listen_again: "Listen again",
    said_guess: (p) => `${p.name}'s guess`,
    said_story: (p) => `What happened, told by ${p.name}`,
    voice_failed: "The sound didn't open. Check your connection and tap again.",
    take_down: "Take it down",
    put_back: "Hang it back",
    taken_down: "Off the tree",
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
