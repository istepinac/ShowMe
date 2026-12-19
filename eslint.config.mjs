export default [
  {
    ignores: [
      "js/AgoraRTC_N-4.20.1.js",
      "js/agora-rtm-sdk-1.4.4.js",
      "node_modules/**",
    ],
  },
  {
    files: ["**/*.js"],
    languageOptions: {
      ecmaVersion: "latest",
      sourceType: "commonjs",
    },
    rules: {
      "no-duplicate-keys": "error",
      "no-unexpected-multiline": "error",
      "no-unreachable": "error",
      "valid-typeof": "error",
      "no-constant-condition": "warn",
    },
  },
];
