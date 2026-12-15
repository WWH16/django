const rules = document.createElement('script');
rules.type = 'speculationrules';
rules.textContent = JSON.stringify({
  prefetch: [{
    where: { and: [{ href_matches: '/admin/*' }, { selector_matches: '#nav-sidebar a' }] },
    eagerness: 'moderate',
  }],
});
document.head.append(rules);
