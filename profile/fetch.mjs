// Reads public GitHub data for the profile cards and saves it to profile/data/github.json.
// Needs GITHUB_TOKEN. Without one it says so and exits cleanly, and the cards use sample data.
import fs from 'node:fs/promises';
import path from 'node:path';

const HERE = import.meta.dirname;
const config = JSON.parse(await fs.readFile(path.join(HERE, 'config.json'), 'utf8'));
const token = process.env.GITHUB_TOKEN;

if (!token) {
  console.log('No GITHUB_TOKEN set, so nothing was fetched. The cards will show sample data.');
  process.exit(0);
}

async function gql(query, variables) {
  const res = await fetch('https://api.github.com/graphql', {
    method: 'POST',
    headers: { Authorization: `bearer ${token}`, 'Content-Type': 'application/json', 'User-Agent': 'profile-cards' },
    body: JSON.stringify({ query, variables }),
  });
  const body = await res.json();
  if (!res.ok || body.errors) {
    throw new Error(`GitHub API ${res.status}: ${JSON.stringify(body.errors ?? body)}`);
  }
  return body.data;
}

const USER = `
query ($login: String!) {
  user(login: $login) {
    login
    name
    followers { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount contributionLevel } }
      }
    }
  }
}`;

const REPOS = `
query ($login: String!, $after: String) {
  user(login: $login) {
    repositories(first: 100, after: $after, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes {
        stargazerCount
        languages(first: 20, orderBy: { field: SIZE, direction: DESC }) { edges { size node { name } } }
      }
    }
  }
}`;

const LEVEL = { NONE: 0, FIRST_QUARTILE: 1, SECOND_QUARTILE: 2, THIRD_QUARTILE: 3, FOURTH_QUARTILE: 4 };

const { user } = await gql(USER, { login: config.username });
if (!user) throw new Error(`No GitHub user called ${config.username}`);

let stars = 0;
let repoCount = 0;
const languages = new Map();
let after = null;
do {
  const page = (await gql(REPOS, { login: config.username, after })).user.repositories;
  repoCount = page.totalCount;
  for (const repo of page.nodes) {
    stars += repo.stargazerCount;
    for (const { size, node } of repo.languages.edges) {
      languages.set(node.name, (languages.get(node.name) ?? 0) + size);
    }
  }
  after = page.pageInfo.hasNextPage ? page.pageInfo.endCursor : null;
} while (after);

const cc = user.contributionsCollection;
const data = {
  fetchedAt: new Date().toISOString(),
  login: user.login,
  totals: {
    commits: cc.totalCommitContributions + cc.restrictedContributionsCount,
    prs: user.pullRequests.totalCount,
    issues: user.issues.totalCount,
    stars,
    repos: repoCount,
    followers: user.followers.totalCount,
  },
  languages: [...languages].map(([name, size]) => ({ name, size })).sort((a, b) => b.size - a.size),
  calendar: cc.contributionCalendar.weeks.map((w) =>
    w.contributionDays.map((d) => ({ date: d.date, count: d.contributionCount, level: LEVEL[d.contributionLevel] ?? 0 })),
  ),
};

await fs.mkdir(path.join(HERE, 'data'), { recursive: true });
await fs.writeFile(path.join(HERE, 'data', 'github.json'), JSON.stringify(data, null, 2));
console.log(`Saved data for ${data.login}: ${cc.contributionCalendar.totalContributions} contributions, ${repoCount} repos, ${stars} stars.`);
