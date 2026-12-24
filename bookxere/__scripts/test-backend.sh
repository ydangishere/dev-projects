#!/usr/bin/env bash
# Run the backend Jest suite in parallel groups, each against its own throwaway
# database, CDN folder and port, so the development database is never touched.
# Usage: bash __scripts/test-backend.sh   (requires docker-compose.local.yml up)
cd "$(dirname "$0")/../backend" || exit 1
root="$(cd .. && (pwd -W 2>/dev/null || pwd))"
out="$root/.local/test"
mkdir -p "$out"
npm run build > "$out/build.log" 2>&1 || { tail -20 "$out/build.log"; exit 1; }

groups=(
  "booking.test"
  "user.test"
  "supplier.test|car.test|notification.test|country.test"
  "location.test|database.test|seed-dev.test|pricing.test|index.test|ipinfo.test|sentry.test"
  "stripe.test|paypal.test|sendEmail.test|mail.test"
)
known="$(IFS='|'; echo "${groups[*]}")"
rest="$(ls __tests__/*.test.ts | xargs -n1 basename | sed 's/\.ts$//' | grep -vxE "$known" | paste -sd'|')"
groups+=("$rest")

pids=()
for i in "${!groups[@]}"; do
  cdn="$out/cdn$i"
  (
    export NODE_ENV=test BC_CI=true BC_PORT=$((4100 + i)) BC_DEFAULT_LANGUAGE=en BC_BASE_CURRENCY=USD
    export BC_DB_URI="mongodb://localhost:27018/bookcars_test_$i?replicaSet=rs0&appName=bookcars"
    export BC_CDN_ROOT="$cdn"
    for d in USERS CARS LOCATIONS CONTRACTS LICENSES; do
      l="$(echo $d | tr 'A-Z' 'a-z')"
      export "BC_CDN_$d=$cdn/bookcars/$l" "BC_CDN_TEMP_$d=$cdn/bookcars/temp/$l"
    done
    pattern="$(echo "${groups[$i]}" | sed -E 's/(^|\|)/\1__tests__[\\\\\/]/g')"
    NODE_OPTIONS=--experimental-vm-modules npx jest --coverage=false --forceExit --testPathPatterns "$pattern" > "$out/group$i.log" 2>&1
  ) &
  pids+=($!)
done
status=0
for p in "${pids[@]}"; do wait "$p" || status=1; done
grep -hE "^(PASS|FAIL) " "$out"/group*.log | sort | uniq
grep -hE "^Tests:" "$out"/group*.log
grep -hE "^\s+● .* › " "$out"/group*.log | sort -u
exit $status
