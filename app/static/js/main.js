// C7 · Ümumi skript (T5).
// Planşetdə düymə tez-tez iki dəfə basılır: forma bir dəfədən artıq göndərilməsin.
// Göndərilən formanın düymələri boz görünür (aria-disabled), səhifə yenilənəndə hər şey əvvəlki kimidir.
document.addEventListener('submit', function (e) {
  var forma = e.target;
  if (forma.dataset.gonderilib) {
    e.preventDefault();
    return;
  }
  forma.dataset.gonderilib = '1';
  forma.querySelectorAll('button[type="submit"], button:not([type])').forEach(function (duyme) {
    duyme.setAttribute('aria-disabled', 'true');
  });
});
