{
  inputs = {
    nixpkgs.url = "flake:nixpkgs";
  };
  outputs =
    {
      self,
      nixpkgs,
    }:
    let
      project-name = "edu-il-circulars-index";
      project-version = "0";
      project-dependencies = [
        "beautifulsoup4"
        "luigi"
        "openpyxl"
        "requests"
      ];
      python-pkg = "python3";
      dev-dependencies = [
      ];
      python-dev-dependencies = [
        "ruff"
      ];
      runtime-dependencies = [
        "minify"
      ];
    in
    let
      forAllSystems = nixpkgs.lib.genAttrs nixpkgs.lib.systems.flakeExposed;
      pkgs = forAllSystems (system: nixpkgs.legacyPackages.${system});
      pkgs-list = forAllSystems (system: dep-list: map (dep: pkgs.${system}.${dep}) dep-list);
      python = forAllSystems (system: pkgs.${system}.${python-pkg});
      py-pkgs-list = forAllSystems (system: dep-list: map (dep: python.${system}.pkgs.${dep}) dep-list);
    in
    {
      formatter = forAllSystems (
        system:
        pkgs.${system}.treefmt.withConfig {
          runtimeInputs = (py-pkgs-list.${system} [ "ruff" ]) ++ [
            pkgs.${system}.nixfmt
          ];
          settings = {
            formatter.nixfmt = {
              command = "nixfmt";
              includes = [ "*.nix" ];
            };
            formatter.ruff-format = {
              command = "ruff";
              options = [ "format" ];
              includes = [ "*.py" ];
            };
            formatter.ruff-isort = {
              command = "ruff";
              options = [
                "check"
                "--select=I" # I=sort imports
                "--fix"
              ];
              includes = [ "*.py" ];
            };
          };
        }
      );

      packages = forAllSystems (
        system:
        let
          pyproject-toml = ''
            [build-system]
            requires = ["setuptools >= 77.0.3"]
            build-backend = "setuptools.build_meta"
            [project]
            name = ${builtins.toJSON project-name}
            version = ${builtins.toJSON project-version}
            dependencies = ${builtins.toJSON project-dependencies}
            [project.scripts]
            ${project-name} = "${builtins.replaceStrings [ "-" ] [ "_" ] project-name}:main"
            [tool.setuptools.package-data]
            "*" = ["*"]
          '';
        in
        {
          default = (
            python.${system}.pkgs.buildPythonApplication {
              pname = project-name;
              version = project-version;
              src = ./.;
              pyproject = true;
              build-system = [ python.${system}.pkgs.setuptools ];
              dependencies = py-pkgs-list.${system} project-dependencies;
              preBuild = ''
                cat > pyproject.toml <<EOF
                ${pyproject-toml}
                EOF
              '';
              nativeBuildInputs = [ pkgs.${system}.makeWrapper ];
              propagatedBuildInputs = pkgs-list.${system} runtime-dependencies;
              postInstall = ''
                wrapProgram "$out/bin/${project-name}" \
                  --prefix PATH : ${nixpkgs.lib.makeBinPath (pkgs-list.${system} runtime-dependencies)}
              '';
            }
          );

          dist = self.outputs.packages.${system}.default.overrideAttrs {
            pypaBuildFlags = [ "--sdist" ];
            installPhase = ''
              runHook preInstall
              mkdir "$out"
              cp -r dist "$out"/
              # Intentionally skipping `runHook postInstall`
            '';
          };
        }
      );

      devShells = forAllSystems (system: {
        default = pkgs.${system}.mkShellNoCC {
          name = "${project-name}-shell";
          packages = [
            python.${system}
          ]
          ++ (py-pkgs-list.${system} (project-dependencies ++ python-dev-dependencies))
          ++ (map (dep: pkgs.${system}.${dep}) (dev-dependencies ++ runtime-dependencies));
          shellHook = ''
            export PYTHONPATH=src:''$PYTHONPATH
            export PYTHONSAFEPATH=yes
          '';
        };
      });
    };
}
